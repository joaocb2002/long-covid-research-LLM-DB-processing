"""Summarize production state and record native worker assignments or failures."""
import argparse
from datetime import datetime, timezone
import json
import os
import sqlite3

from ledger import BASE, DB, STATE, digest, open_db
from accept import accept
from usage import capture
from visibility import check_workers


def add_event(batch, worker, event, explanation=None):
    with (STATE / 'assignments.jsonl').open('a') as out:
        timestamp = datetime.now(timezone.utc).isoformat()
        out.write(json.dumps({'utc':timestamp,'batch':batch,'worker':worker,
                              'event':event,'explanation':explanation}) + '\n')
        out.flush()
        os.fsync(out.fileno())


def status():
    history = STATE / 'assignments.jsonl'
    events = {}
    if history.exists():
        for line in history.read_text().splitlines():
            event = json.loads(line)
            events[event['batch']] = event
    with open_db() as db:
        for table in ('batch','message'):
            print(table,dict(db.execute(f'SELECT status,COUNT(*) FROM {table} GROUP BY status')))
        print('Threads with complete message review', db.execute("""
            SELECT COUNT(*) FROM thread t WHERE t.read_error IS NULL AND NOT EXISTS
            (SELECT 1 FROM message m WHERE m.thread=t.id AND m.status IN ('pending','failed'))
            """).fetchone()[0])
        candidates = db.execute("SELECT id FROM batch WHERE status <> 'accepted' ORDER BY id")
        ready, assigned, next_ids = [], [], []
        for (bid,) in candidates:
            if (BASE / 'batches' / f'{bid:06}.json').exists():
                ready.append(bid)
            elif events.get(bid, {}).get('event') == 'assigned':
                assigned.append((bid, events[bid]['worker']))
            elif len(next_ids) < 12:
                next_ids.append(bid)
        print('Files awaiting validation',ready)
        print('Unaccepted recorded assignments',assigned)
        print('Next unassigned batch IDs',next_ids)


def audit():
    visibility = {
        event['batch']:event['primaries']
        for event in map(json.loads,(STATE/'source_visibility.jsonl').read_text().splitlines())
    }
    with open_db() as db:
        db.execute('BEGIN')
        batches = list(db.execute("SELECT id,primary_count,result_sha256 FROM batch WHERE status='accepted'"))
        for bid,count,sha in batches:
            path = BASE/'batches'/f'{bid:06}.json'
            if digest(path.read_bytes()) != sha or visibility.get(bid) != count:
                raise ValueError(f'Accepted artifact or source visibility mismatch for batch {bid}')
        actual = db.execute("SELECT COUNT(*) FROM message WHERE status IN ('findings','no_finding')").fetchone()[0]
        if actual != sum(row['primary_count'] for row in batches):
            raise ValueError('Accepted batch and message counts disagree')
        if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise ValueError('SQLite integrity check failed')
    print(f'Verified {len(batches):,} accepted artifacts and source visibility for {actual:,} messages.')


def ingest(bid):
    run = json.loads((STATE/'run.json').read_text())
    parent = run['coordinator_thread_id']
    with open_db() as db:
        if not check_workers(db,parent,[bid]):
            raise SystemExit(1)
    with sqlite3.connect(DB) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        accept(db,bid)
    names = [entry['worker'] for entry in
             map(json.loads,(STATE/'assignments.jsonl').read_text().splitlines()) if entry['batch']==bid]
    capture(parent,{names[-1] if names else f'/root/batch_{bid:06}'})


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status','audit','assign','fail','ingest'))
    parser.add_argument('--batch',type=int)
    parser.add_argument('--worker')
    parser.add_argument('--reason')
    args = parser.parse_args()
    if args.action == 'status':
        status()
        return
    if args.action == 'audit':
        audit()
        return
    if args.action == 'ingest':
        if args.batch is None:
            parser.error('Specify the finalized batch to ingest')
        ingest(args.batch)
        return
    if args.batch is None or not args.worker:
        parser.error('Record a batch and actual native worker name')
    if args.action == 'fail':
        if not args.reason:
            parser.error('Record the observed failure')
        with sqlite3.connect(DB) as db:
            changed = db.execute("UPDATE batch SET status='failed' WHERE id=? AND status <> 'accepted'",
                                 (args.batch,))
            if changed.rowcount != 1:
                raise ValueError('Unknown or already accepted batch')
            db.execute("UPDATE message SET status='failed' WHERE batch=? AND status='pending'",(args.batch,))
    add_event(args.batch,args.worker,'assigned' if args.action == 'assign' else 'failed',args.reason)


if __name__ == '__main__':
    main()
