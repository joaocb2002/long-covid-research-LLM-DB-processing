"""Package the final corrected research rows and collection inventory for offline use."""
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from ledger import DB, REPO, STATE

DEST = REPO / 'data' / 'research.sqlite3.gz'


def build(path):
    # Populate new pages with selected fields. A copy of the working file would
    # also carry operational tables, original correction records and free pages.
    with sqlite3.connect(path, uri=True) as db:
        db.execute('ATTACH DATABASE ? AS ledger', (DB.as_uri() + '?mode=ro',))
        db.executescript("""
            BEGIN;
            CREATE TABLE thread AS
                SELECT id, saved, reported, flagged, read_error FROM ledger.thread ORDER BY id;
            CREATE TABLE membership AS
                SELECT query, thread, rank FROM ledger.membership ORDER BY query, rank;
            CREATE TABLE batch AS SELECT id, status FROM ledger.batch ORDER BY id;
            CREATE TABLE message AS
                SELECT n, reddit_id, thread, pos, parent, account, date, batch, status
                FROM ledger.message ORDER BY n;
            CREATE TABLE observation AS
                SELECT id, n, feature, assertion, provenance, episode,
                       start, length(quote) AS span_length, context_n, context_start,
                       length(context_quote) AS context_length,
                       CASE
                           WHEN feature = 'treatment_use' THEN json_object(
                               'name', json_extract(detail, '$.name'),
                               'response', json_extract(detail, '$.response'),
                               'adverse', length(coalesce(json_extract(detail, '$.adverse'), '')) > 0)
                           WHEN feature LIKE '%_modifier' THEN json_object(
                               'effect', coalesce(json_extract(detail, '$.effect'), 'unclear'))
                           ELSE '{}'
                       END AS detail
                FROM ledger.observation ORDER BY id;
            CREATE TABLE episode_link AS SELECT n, episode, other_n, other_episode, support
                FROM ledger.episode_link ORDER BY n, episode, other_n, other_episode;
            CREATE TABLE inventory(measure TEXT PRIMARY KEY, count INTEGER NOT NULL);
            CREATE UNIQUE INDEX thread_id ON thread(id);
            CREATE UNIQUE INDEX message_id ON message(n);
            CREATE INDEX message_thread ON message(thread, pos);
            CREATE INDEX message_account ON message(account);
            CREATE UNIQUE INDEX batch_id ON batch(id);
            CREATE UNIQUE INDEX observation_id ON observation(id);
            CREATE INDEX observation_message ON observation(n);
            CREATE UNIQUE INDEX membership_rank ON membership(query, rank);
        """)
        collection = json.loads((STATE / 'inventory.json').read_text())
        collection.pop('batches')  # Historical pre-repacking plan.
        db.executemany('INSERT INTO inventory VALUES (?, ?)', sorted(collection.items()))


def main():
    with TemporaryDirectory(dir=DEST.parent) as temp:
        path = Path(temp) / 'research.sqlite3'
        build(path)
        archive = path.with_suffix('.sqlite3.gz')
        with path.open('rb') as src, archive.open('wb') as dst:
            with gzip.GzipFile(filename='', mode='wb', fileobj=dst, mtime=0) as compressed:
                shutil.copyfileobj(src, compressed)
        archive.replace(DEST)


if __name__ == '__main__':
    main()
