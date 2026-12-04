"""Validate completed production batches and commit each in a separate transaction."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import re

from ledger import BASE, DB, STATE, digest, open_db, render_batch

CORE = set('ABC')
ASSERTIONS = {'clear', 'interpreted', 'uncertain', 'denied'}
SUPPORT = {'clear', 'interpreted'}
RESPONSES = {'benefit', 'no_benefit', 'worsening', 'mixed', 'temporary', 'unknown'}
EFFECTS = {'relief', 'reduced_awareness', 'improved_coping', 'worsening', 'no_change', 'unclear'}
PROTOCOL = BASE / 'protocol-v1.md'
FEATURES = CORE | {'treatment_use'}
for line in PROTOCOL.read_text().split('## Vocabulary')[1].split('## Output schema')[0].splitlines():
    if line.startswith(('- Symptoms:', '- Timing and appraisal:', '- Context:', '- Function:')):
        FEATURES.update(re.findall(r'[a-z]+(?:_[a-z]+)+|(?:dizziness|heaviness|fatigue|pem|persistent|episodic|duration)\b',
                                   line.split(':', 1)[1].split('. ', 1)[0]))


def check(ok, error):
    if not ok:
        raise ValueError(error)


def quote_start(rows, n, quote):
    check(isinstance(quote, str) and 0 < len(quote) <= 500 and quote.strip(), f'Invalid quote at {n}')
    start = rows[n][-1].find(quote)
    check(start >= 0, f'Quote mismatch at {n}: {quote!r}')
    return start


def episode_valid(label):
    return isinstance(label, str) and 0 < len(label) <= 32 and label.strip() == label


def validate_detail(code, detail, n):
    check(isinstance(detail, dict), f'Invalid detail at {n}')
    check(all(isinstance(x, str) and x.strip() and len(x) <= 500 for x in detail.values()), f'Invalid detail at {n}')
    allowed = {'note'}
    if code == 'treatment_use':
        check(detail.get('name') and detail.get('response') in RESPONSES, f'Invalid treatment at {n}')
        allowed |= {'name', 'response', 'target', 'dose', 'duration', 'adverse'}
    if code == 'duration':
        check(detail.get('duration'), f'Missing duration at {n}')
        allowed.add('duration')
    if code.endswith('_modifier'):
        check(detail.get('effect', 'unclear') in EFFECTS, f'Invalid modifier effect at {n}')
        allowed |= {'effect', 'target'}
    check(detail.keys() <= allowed, f'Invalid detail keys at {n}')


def accept(db, bid, supersede_reason=None, *, staged=None):
    path = staged if staged is not None else BASE / 'batches' / f'{bid:06}.json'
    raw = path.read_bytes()
    sha = digest(raw)
    batch = db.execute('SELECT * FROM batch WHERE id=?', (bid,)).fetchone()
    check(batch is not None, f'Unknown batch {bid}')
    if batch['status'] == 'accepted':
        if batch['result_sha256'] == sha and staged is None:
            print(f'{bid:06} already accepted')
            return
        check(batch['result_sha256'] == sha or supersede_reason, f'Accepted file changed for batch {bid}')
    else:
        check(not supersede_reason, f'No accepted version to supersede for batch {bid}')
    run = json.loads((STATE / 'run.json').read_text())
    protocol_names = ['specification.txt', 'protocol-v1.md']
    if bid >= run['clarification_first_batch']:
        protocol_names.append('protocol-v1.1-clarification.md')
    for name in protocol_names:
        check(digest((BASE / name).read_bytes()) == run['analysis_hashes'][name], f'{name} changed')
    payload = json.loads(raw)
    check(isinstance(payload, dict) and set(payload) == {'schema','batch','reviewed','observations','links'},
          f'Invalid manifest fields for batch {bid}')
    check(type(payload['schema']) is int and payload['schema'] == 1
          and type(payload['batch']) is int and payload['batch'] == bid, 'Wrong schema or batch')
    rows = {r[1]: r for r in render_batch(db, bid)}
    expected = {n for n, r in rows.items() if r[0] == 'P'}
    reviewed = payload['reviewed']
    check(isinstance(reviewed, list) and all(type(n) is int for n in reviewed), 'Invalid reviewed list')
    check(len(reviewed) == len(expected) == batch['primary_count'] and set(reviewed) == expected,
          'Reviewed ledger mismatch')
    observations, findings, episodes = set(), set(), set()
    check(isinstance(payload['observations'], list), 'Invalid observations')
    for item in payload['observations']:
        check(isinstance(item, list) and len(item) == 8, f'Invalid observation: {item!r}')
        n, code, assertion, provenance, episode, quote, detail, context = item
        check(type(n) is int and n in expected, f'Observation outside primary assignment: {n}')
        check(code in FEATURES and assertion in ASSERTIONS and provenance in {'direct', 'endorsement'},
              f'Invalid observation codes at {n}: {code}')
        check(episode is None or episode_valid(episode), f'Invalid episode at {n}')
        start = quote_start(rows, n, quote)
        validate_detail(code, detail, n)
        context_n, context_quote, context_start = None, None, None
        if provenance == 'endorsement':
            check(isinstance(context, list) and len(context) == 2, f'Missing endorsement context at {n}')
            context_n, context_quote = context
            check(type(context_n) is int and context_n in rows and context_n != n
                  and rows[context_n][4] == rows[n][4], f'Invalid context at {n}')
            context_start = quote_start(rows, context_n, context_quote)
        else:
            check(context is None, f'Direct observation at {n} has endorsement context')
        detail_json = json.dumps(detail, sort_keys=True, ensure_ascii=False)
        key = (n, code, assertion, provenance, episode, quote, start, detail_json,
               context_n, context_quote, context_start)
        check(key not in observations, f'Duplicate observation at {n}')
        observations.add(key)
        findings.add(n)
        if episode is not None:
            episodes.add((n, episode))

    links, seen_links = [], set()
    check(isinstance(payload['links'], list), 'Invalid links')
    for item in payload['links']:
        check(isinstance(item, list) and len(item) == 6, f'Invalid link: {item!r}')
        n, episode, other, other_episode, support, quote = item
        check(type(n) is int and n in expected and type(other) is int and other in rows and n != other,
              f'Link outside assigned context at {n}')
        check(rows[n][2] is not None and rows[n][2] == rows[other][2], f'Link crosses accounts at {n}')
        check(episode_valid(episode) and episode_valid(other_episode) and (n, episode) in episodes
              and (other not in expected or (other, other_episode) in episodes), f'Unknown linked episode at {n}')
        check(support in SUPPORT | {'uncertain'}, f'Invalid link support at {n}')
        pair = tuple(sorted(((n, episode), (other, other_episode))))
        check(pair not in seen_links, f'Duplicate link at {n}')
        seen_links.add(pair)
        links.append((n, episode, other, other_episode, support, quote, quote_start(rows, n, quote)))

    if staged is not None:
        print(f'{bid:06} validated {len(reviewed)} messages, {len(observations)} observations, {len(links)} links')
        return

    with db:
        db.execute('BEGIN IMMEDIATE')
        actual = db.execute('SELECT status,result_sha256 FROM batch WHERE id=?', (bid,)).fetchone()
        check(tuple(actual) == (batch['status'],batch['result_sha256']), f'Batch changed during validation: {bid}')
        db.execute("""CREATE TABLE IF NOT EXISTS episode_link_evidence(
                    n INTEGER, episode TEXT, other_n INTEGER, other_episode TEXT,
                    quote TEXT NOT NULL, start INTEGER NOT NULL,
                    PRIMARY KEY(n,episode,other_n,other_episode))""")
        previous_statuses = ('pending','failed')
        if supersede_reason:
            previous_statuses = ('findings','no_finding')
            old_obs = [dict(r) for r in db.execute(
                'SELECT o.* FROM observation o JOIN message m USING(n) WHERE m.batch=?',(bid,))]
            if db.execute("SELECT 1 FROM sqlite_schema WHERE name='correction'").fetchone():
                corrected = {r[0] for r in db.execute('SELECT observation_id FROM correction')}
                check(not corrected.intersection(r['id'] for r in old_obs), 'Batch has source-reviewed corrections')
            old_links = [dict(r) for r in db.execute("""
                SELECT l.*,e.quote,e.start FROM episode_link l JOIN message m ON m.n=l.n
                JOIN episode_link_evidence e USING(n,episode,other_n,other_episode) WHERE m.batch=?""",(bid,))]
            db.execute("""CREATE TABLE IF NOT EXISTS batch_revision(
                        id INTEGER PRIMARY KEY, batch INTEGER NOT NULL, revised_utc TEXT NOT NULL,
                        original_hash TEXT NOT NULL, replacement_hash TEXT NOT NULL, reason TEXT NOT NULL,
                        original_observations TEXT NOT NULL, original_links TEXT NOT NULL)""")
            db.execute("""INSERT INTO batch_revision(batch,revised_utc,original_hash,replacement_hash,reason,
                        original_observations,original_links) VALUES (?,?,?,?,?,?,?)""",
                       (bid,datetime.now(timezone.utc).isoformat(),batch['result_sha256'],sha,supersede_reason,
                        json.dumps(old_obs,ensure_ascii=False),json.dumps(old_links,ensure_ascii=False)))
            for table in ('observation','episode_link','episode_link_evidence'):
                db.execute(f'DELETE FROM {table} WHERE n IN (SELECT n FROM message WHERE batch=?)',(bid,))
        db.executemany("""INSERT INTO observation
                       (n,feature,assertion,provenance,episode,quote,start,detail,context_n,context_quote,context_start)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                       sorted(observations, key=lambda record: (record[0], record[1], repr(record))))
        db.executemany('INSERT INTO episode_link VALUES (?,?,?,?,?)', [r[:5] for r in links])
        db.executemany('INSERT INTO episode_link_evidence VALUES (?,?,?,?,?,?)',
                       [(*r[:4], *r[5:]) for r in links])
        changed = db.executemany("UPDATE message SET status=? WHERE n=? AND status IN (?,?)",
                                 [('findings' if n in findings else 'no_finding', n, *previous_statuses)
                                  for n in reviewed])
        check(changed.rowcount == len(reviewed), f'Message already processed in batch {bid}')
        db.execute("UPDATE batch SET status='accepted', accepted_at=?, result_sha256=? WHERE id=?",
                   (datetime.now(timezone.utc).isoformat(), sha, bid))
    print(f'{bid:06} accepted {len(reviewed)} messages, {len(findings)} with findings, {len(observations)} observations')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batches', type=int, nargs='+')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--supersede-reason')
    action.add_argument('--validate-staged', type=Path, help='Validate a staged file against the read-only ledger')
    args = parser.parse_args()
    if (args.supersede_reason or args.validate_staged) and len(args.batches)!=1:
        parser.error('Specify one batch for a versioned correction or staged file')
    if args.validate_staged:
        with open_db() as db:
            accept(db, args.batches[0], staged=args.validate_staged)
        raise SystemExit(0)
    with sqlite3.connect(DB) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        for bid in args.batches:
            accept(db, bid, args.supersede_reason)
