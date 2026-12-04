"""Consolidate only a never-dispatched suffix of the production assignment ledger."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from itertools import groupby
import json
import os
import sqlite3

from ledger import DB, STATE, load_thread, source_text


def repack(first, target):
    history = STATE / 'assignments.jsonl'
    assignments = list(map(json.loads,history.read_text().splitlines())) if history.exists() else []
    if any(entry['batch'] >= first for entry in assignments):
        raise SystemExit('Choose a suffix beyond every dispatched batch.')
    with sqlite3.connect(DB) as db:
        db.execute('BEGIN IMMEDIATE')
        old = dict(db.execute('SELECT id,primary_count FROM batch WHERE id>=? AND status=\'pending\' ORDER BY id',
                              (first,)))
        actual = db.execute('SELECT COUNT(*) FROM batch WHERE id>=?',(first,)).fetchone()[0]
        if not old or len(old) != actual:
            raise ValueError('The suffix must consist entirely of pending batches.')
        rows = db.execute('SELECT n,thread,pos,status FROM message WHERE batch>=? ORDER BY n',(first,))
        sizes, counts, mapping = Counter(), Counter(), []
        batch = first
        for tid, thread_rows in groupby(rows,lambda r:r[1]):
            source = load_thread(db,tid)
            measures = []
            for n,_,pos,status in thread_rows:
                if status != 'pending':
                    raise ValueError('Dispatched or completed content in the suffix')
                body = source_text(source[pos],pos==0)
                measures.append((n,len(json.dumps(body,ensure_ascii=False))+75))
            if sizes[batch] and sizes[batch]+sum(cost for _,cost in measures)>target:
                batch += 1
            for n,cost in measures:
                if sizes[batch] and sizes[batch]+cost>target:
                    batch += 1
                counts[batch] += 1
                sizes[batch] += cost
                mapping.append((batch,n))
        if len(mapping) != sum(old.values()) or len(counts)>=len(old):
            raise ValueError('The new packing has incorrect coverage or offers no reduction.')
        db.execute('DELETE FROM batch WHERE id>=?',(first,))
        db.executemany('INSERT INTO batch(id,primary_count,estimated_chars) VALUES (?,?,?)',
                       [(bid,count,sizes[bid]) for bid,count in counts.items()])
        updated = db.executemany('UPDATE message SET batch=? WHERE n=? AND status=\'pending\'',mapping)
        if updated.rowcount != len(mapping):
            raise ValueError('The new ledger failed to update each pending message once.')
        verified = dict(db.execute('SELECT batch,COUNT(*) FROM message WHERE batch>=? GROUP BY batch',(first,)))
        if verified != dict(counts):
            raise ValueError('The new ledger failed to reconcile batch coverage.')
        db.execute("""CREATE TABLE IF NOT EXISTS packing_revision(
                    utc TEXT NOT NULL, first_batch INTEGER PRIMARY KEY, target_chars INTEGER NOT NULL,
                    prior_batches INTEGER NOT NULL, new_batches INTEGER NOT NULL, messages INTEGER NOT NULL)""")
        db.execute('INSERT INTO packing_revision VALUES (?,?,?,?,?,?)',
                   (datetime.now(timezone.utc).isoformat(),first,target,len(old),len(counts),len(mapping)))
    print(f'Repacked {len(mapping):,} never-dispatched messages from {len(old):,} into {len(counts):,} batches.')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first_batch',type=int)
    parser.add_argument('--target',type=int,default=70_000)
    args = parser.parse_args()
    repack(args.first_batch,args.target)
