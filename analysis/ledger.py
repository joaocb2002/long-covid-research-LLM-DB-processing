"""Pack the fixed export and serve primary/context messages without copying the corpus."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

BASE = Path(__file__).resolve().parent
REPO = BASE.parent
EXPORT = REPO / 'exports/covidlonghaulers'
THREADS = EXPORT / 'threads/f4800cde80622233'
STATE = BASE / 'state'
DB = STATE / 'extraction.sqlite3'
TARGET = 54_000  # Roughly 12k–20k tokens of English source and compact metadata.
SENTINELS = {'[removed]', '[deleted]'}
LINKED_CONTEXT_FIRST_BATCH = 19
REDDIT_LINK = re.compile(
    r'https://(?:(?:www|old|new)\.)?reddit\.com/(?:r/[A-Za-z0-9_]+/)?comments/'
    r'([a-z0-9]+)(?:/[^/\s?#]+/([a-z0-9]+))?', re.IGNORECASE)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def source_text(row, post):
    body = row.get('body')
    if not isinstance(body, str) or body.strip().lower() in SENTINELS:
        body = ''
    title = row.get('title') if post else ''
    return '\n'.join(part for part in (title, body) if isinstance(part, str) and part)


def initialize():
    if DB.exists():
        raise SystemExit('Existing ledger retained. Use status to inspect it.')
    temporary = STATE / 'inventory.sqlite3.tmp'
    if temporary.exists():
        raise SystemExit('Inspect interrupted inventory before rebuilding.')
    db = sqlite3.connect(temporary)
    db.executescript("""
        CREATE TABLE input(path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, bytes INTEGER NOT NULL);
        CREATE TABLE thread(id TEXT PRIMARY KEY, saved INTEGER, reported INTEGER,
            flagged INTEGER, notes TEXT, read_error TEXT);
        CREATE TABLE membership(query TEXT, thread TEXT, rank INTEGER,
            PRIMARY KEY(query, thread), UNIQUE(query, rank));
        CREATE TABLE account(code INTEGER PRIMARY KEY, author_id TEXT NOT NULL UNIQUE);
        CREATE TABLE batch(id INTEGER PRIMARY KEY, primary_count INTEGER NOT NULL,
            estimated_chars INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            accepted_at TEXT, result_sha256 TEXT);
        CREATE TABLE message(n INTEGER PRIMARY KEY, reddit_id TEXT NOT NULL UNIQUE,
            thread TEXT NOT NULL, pos INTEGER NOT NULL, parent TEXT, account INTEGER,
            date TEXT, batch INTEGER, status TEXT NOT NULL, UNIQUE(thread,pos));
        CREATE INDEX message_batch ON message(batch,n);
        CREATE INDEX message_thread ON message(thread,pos);
        CREATE TABLE observation(id INTEGER PRIMARY KEY, n INTEGER NOT NULL REFERENCES message(n),
            feature TEXT NOT NULL, assertion TEXT NOT NULL, provenance TEXT NOT NULL,
            episode TEXT, quote TEXT NOT NULL, start INTEGER NOT NULL, detail TEXT NOT NULL,
            context_n INTEGER REFERENCES message(n), context_quote TEXT, context_start INTEGER);
        CREATE INDEX observation_message ON observation(n);
        CREATE TABLE episode_link(n INTEGER NOT NULL REFERENCES message(n), episode TEXT NOT NULL,
            other_n INTEGER NOT NULL REFERENCES message(n), other_episode TEXT NOT NULL,
            support TEXT NOT NULL, PRIMARY KEY(n,episode,other_n,other_episode));
    """)
    manifest = {}
    counts = Counter()

    def read(path):
        raw = path.read_bytes()
        manifest[str(path.relative_to(REPO))] = (digest(raw), len(raw))
        return raw

    queries = read(REPO / 'backfill_queries.txt').decode().splitlines()
    by_id = {}
    finished = set()
    for path in sorted(EXPORT.glob('*/*/index.json')):
        index = json.loads(path.read_bytes())
        q = index['query']
        if q not in queries or index['status'] != 'finished':
            continue
        if q in finished:
            raise ValueError(f'Multiple finished indexes for {q}')
        finished.add(q)
        read(path)
        if index['matching_posts_fetched'] != len(index['results']):
            raise ValueError(f'Incomplete membership for {q}')
        for rank, row in enumerate(index['results'], 1):
            tid = row['post_id']
            if (path.parent / row['file']).resolve() != THREADS / f'{tid}.json' or row['rank'] != rank:
                raise ValueError(f'Unexpected index entry for {q}, {tid}')
            db.execute('INSERT INTO membership VALUES (?,?,?)', (q, tid, rank))
            by_id.setdefault(tid, []).append((row['comments_saved'], row['comments_may_be_incomplete']))
    if finished != set(queries):
        raise ValueError('Missing finished query index')
    paths = sorted(THREADS.glob('*.json'))
    if {p.stem for p in paths} != set(by_id):
        raise ValueError('Canonical files disagree with finished index union')
    accounts = {}
    batch, size, number = 1, 0, 0
    batch_counts = Counter()
    batch_sizes = Counter()
    for path in paths:
        tid = path.stem
        try:
            d = json.loads(read(path))
            post, comments = d['post'], d['comments']
            if not isinstance(comments, list) or post['id'] != tid:
                raise ValueError('Malformed thread')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            saved, flagged = by_id[tid][0]
            db.execute('INSERT INTO thread VALUES (?,?,?,?,?,?)',
                       (tid, saved, None, flagged, '[]', type(exc).__name__))
            counts['unreadable_threads'] += 1
            counts['unreadable_thread_messages_from_index'] += 1 + saved
            continue
        flagged = bool(d['comments_may_be_incomplete'])
        if set(by_id[tid]) != {(len(comments), flagged)}:
            raise ValueError(f'Index coverage disagrees for {tid}')
        db.execute('INSERT INTO thread VALUES (?,?,?,?,?,NULL)',
                   (tid, len(comments), post.get('comment_count'), flagged,
                    json.dumps({'notes': d['comments_notes'], 'error': d['comments_error']})))
        counts.update(posts=1, comments=len(comments), flagged_threads=flagged,
                      zero_comment_threads=not comments)
        rows = [post, *comments]
        texts = [source_text(row, i == 0) for i, row in enumerate(rows)]
        costs = [len(json.dumps(t, ensure_ascii=False)) + 75 for t in texts]
        total = sum(costs)
        if size and size + total > TARGET:
            batch, size = batch + 1, 0
        for pos, (row, body, cost) in enumerate(zip(rows, texts, costs)):
            number += 1
            mid = row['reddit_id']
            parent = row.get('parent_id') if pos else None
            if (mid != ('t1_' if pos else 't3_') + row['id']
                    or (pos and row['post_id'] != tid)):
                raise ValueError(f'Identifier mismatch {tid}, {mid}')
            aid = row.get('author_id')
            code = accounts.setdefault(aid, len(accounts) + 1) if aid is not None else None
            if body.strip():
                if size and size + cost > TARGET:
                    batch, size = batch + 1, 0
                assigned = batch
                batch_counts[batch] += 1
                batch_sizes[batch] += cost
                size += cost
            else:
                assigned = None
                counts['unavailable_messages'] += 1
            db.execute('INSERT INTO message VALUES (?,?,?,?,?,?,?,?,?)',
                       (number, mid, tid, pos, parent, code, row.get('created_at'), assigned,
                        'pending' if assigned else 'unavailable'))
    for aid, code in accounts.items():
        db.execute('INSERT INTO account VALUES (?,?)', (code, aid))
    for bid, count in batch_counts.items():
        db.execute('INSERT INTO batch(id,primary_count,estimated_chars) VALUES (?,?,?)',
                   (bid, count, batch_sizes[bid]))
    db.executemany('INSERT INTO input VALUES (?,?,?)', [(p, *values) for p, values in sorted(manifest.items())])
    if sum(batch_counts.values()) + counts['unavailable_messages'] != number:
        raise ValueError('Ledger partition mismatch')
    counts.update(accounts=len(accounts), batches=len(batch_counts),
                  query_memberships=db.execute('SELECT COUNT(*) FROM membership').fetchone()[0],
                  missing_comment_parents=db.execute("""
                  SELECT COUNT(*) FROM message m LEFT JOIN message p ON p.reddit_id=m.parent AND p.thread=m.thread
                  WHERE m.pos>0 AND p.n IS NULL
                  """).fetchone()[0])
    db.commit()
    db.close()
    with (STATE / 'inputs.sha256').open('x') as out:
        for path, (sha, _) in sorted(manifest.items()):
            out.write(f'{sha}  {path}\n')
    os.chmod(STATE / 'inputs.sha256', 0o400)
    (STATE / 'inventory.json').write_text(json.dumps(counts, indent=2, sort_keys=True) + '\n')
    temporary.rename(DB)
    print(json.dumps(counts, sort_keys=True))


def open_db(path=DB):
    db = sqlite3.connect(f'{path.resolve().as_uri()}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


def load_thread(db, tid):
    path = THREADS / f'{tid}.json'
    expected = db.execute('SELECT sha256 FROM input WHERE path=?',
                          (str(path.relative_to(REPO)),)).fetchone()[0]
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f'Source hash changed: {tid}')
    d = json.loads(raw)
    return [d['post'], *d['comments']]


def render_batch(db, bid):
    primary = list(db.execute('SELECT * FROM message WHERE batch=? ORDER BY n', (bid,)))
    if not primary:
        raise ValueError(f'Unknown or empty batch {bid}')
    seen_context = set()
    p_numbers = {r['n'] for r in primary}
    records = []
    cached_tid = None
    for row in primary:
        tid = row['thread']
        if cached_tid != tid:
            source = load_thread(db, tid)
            thread_rows = {r['reddit_id']: r for r in db.execute('SELECT * FROM message WHERE thread=?', (tid,))}
            cached_tid = tid

        def record(r, role):
            parent = thread_rows.get(r['parent'])
            return [role, r['n'], r['account'], parent['n'] if parent else None, tid,
                    r['date'][:10] if r['date'] else None, source_text(source[r['pos']], r['pos'] == 0)]

        chain = []
        ancestor = thread_rows.get(row['parent'])
        visited = {row['n']}
        while ancestor and ancestor['n'] not in visited:
            n = ancestor['n']
            visited.add(n)
            if n not in p_numbers and n not in seen_context:
                chain.append(record(ancestor, 'C'))
                seen_context.add(n)
            ancestor = thread_rows.get(ancestor['parent'])
        records.extend(reversed(chain))
        primary_record = record(row, 'P')
        # A link by the same source account can provide continuity across threads.
        if bid >= LINKED_CONTEXT_FIRST_BATCH and row['account'] is not None:
            for post, comment in REDDIT_LINK.findall(primary_record[-1]):
                mid = ('t1_' + comment if comment else 't3_' + post).lower()
                linked = db.execute('SELECT * FROM message WHERE reddit_id=? AND account=? AND thread=?',
                                    (mid, row['account'], post.lower())).fetchone()
                if linked and linked['n'] not in p_numbers and linked['n'] not in seen_context:
                    linked_source = load_thread(db, linked['thread'])
                    parent = db.execute('SELECT n FROM message WHERE reddit_id=? AND thread=?',
                                        (linked['parent'],linked['thread'])).fetchone()
                    records.append(['C',linked['n'],linked['account'],parent[0] if parent else None,
                                    linked['thread'],linked['date'][:10] if linked['date'] else None,
                                    source_text(linked_source[linked['pos']],linked['pos']==0)])
                    seen_context.add(linked['n'])
        records.append(primary_record)
    return records


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    subs.add_parser('init')
    subs.add_parser('status')
    show = subs.add_parser('show')
    show.add_argument('batch', type=int)
    show.add_argument('--offset', type=int, default=0)
    show.add_argument('--limit', type=int)
    fragment = subs.add_parser('fragment')
    fragment.add_argument('batch', type=int)
    fragment.add_argument('message', type=int)
    fragment.add_argument('--offset', type=int, default=0)
    args = parser.parse_args()
    if args.command == 'init':
        initialize()
        return
    with open_db() as db:
        if args.command == 'status':
            for table in ('message', 'batch'):
                print(table, dict(db.execute(f'SELECT status,COUNT(*) FROM {table} GROUP BY status')))
            return
        records = render_batch(db, args.batch)
        if args.command == 'fragment':
            match = next((r for r in records if r[1] == args.message),None)
            if match is None or not 0 <= args.offset < len(match[-1]):
                parser.error('Choose an assigned message and valid character offset')
            content = match[-1]
            piece = content[args.offset:args.offset+8000]
            print(json.dumps(['F',args.message,args.offset,len(content),piece],ensure_ascii=False))
            print(json.dumps({'message':args.message,'shown_end':args.offset+len(piece),'characters':len(content)}))
            return
        end = args.offset + args.limit if args.limit is not None else len(records)
        for record in records[args.offset:end]:
            print(json.dumps(record, ensure_ascii=False, separators=(',', ':')))
        print(json.dumps({'batch': args.batch, 'records': len(records),
                          'primaries': sum(r[0] == 'P' for r in records),
                          'offset': args.offset, 'shown_end': min(end, len(records))}))


if __name__ == '__main__':
    main()
