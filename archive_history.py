import json
import random
import sqlite3
import sys
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass

from fetch_posts import ArchiveTimeout, FetchError, RateLimitError, RetryableFetchError, get_json


PAGE_SIZE = 100
REQUEST_DELAY = 2


@dataclass
class Page:
    records: list
    cursor: int | None
    boundary_ids: list
    note: str | None = None


def read_page(session, url, filters, *, ascending, cursor, boundary_ids, limit=PAGE_SIZE):
    key = "after" if ascending else "before"
    params = {**filters, "limit": limit, "sort": "asc" if ascending else "desc"}
    if cursor is not None:
        params[key] = cursor

    time.sleep(REQUEST_DELAY)
    payload = get_json(session, url, params, "Arctic Shift")

    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise FetchError("Arctic Shift returned an unexpected page.")
    if any(not isinstance(row, dict) or not isinstance(row.get("id"), str)
           or not isinstance(row.get("created_utc"), (int, float)) for row in rows):
        raise FetchError("Arctic Shift returned a record without a usable ID or timestamp.")

    seen = set(boundary_ids)
    records = [row for row in rows if row["id"] not in seen]
    if len(rows) < params["limit"]:
        return Page(records, None, [])

    timestamps = [int(row["created_utc"]) for row in rows]
    edge = max(timestamps) if ascending else min(timestamps)
    # Include the final second again so records that share its timestamp survive a page boundary.
    next_cursor = edge - 1 if ascending else edge + 1
    edge_ids = [row["id"] for row, timestamp in zip(rows, timestamps) if timestamp == edge]
    if cursor is not None and next_cursor == cursor:
        note = f"The archive filled a page at timestamp {edge}. Some records at that timestamp may be missing."
        return Page(records, edge, [], note)
    if cursor is not None and (next_cursor < cursor if ascending else next_cursor > cursor):
        raise FetchError("Arctic Shift returned a page that did not advance the timestamp cursor.")
    return Page(records, next_cursor, edge_ids)


@contextmanager
def open_checkpoint(path):
    import fcntl

    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.touch(mode=0o600, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock, closing(sqlite3.connect(path, timeout=30)) as db:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise FetchError(f"This archive backfill is already running: {path.parent}") from error
        if db.execute("PRAGMA journal_mode = WAL").fetchone()[0] != "wal":
            raise FetchError(f"SQLite could not enable write-ahead logging for {path}.")
        db.execute("PRAGMA synchronous = FULL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS posts (
                id TEXT PRIMARY KEY, created INTEGER NOT NULL, payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS post_creation ON posts (created);
            CREATE TABLE IF NOT EXISTS comments (
                post_id TEXT NOT NULL, id TEXT NOT NULL, created INTEGER NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY (post_id, id)
            );
        """)
        yield db


def read_state(db, key):
    row = db.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else None


def load_state(db, key, initial):
    row = read_state(db, key)
    if row is not None:
        return row
    with db:
        write_state(db, key, initial)
    return initial


def write_state(db, key, state):
    db.execute("INSERT OR REPLACE INTO state VALUES (?, ?)", (key, json.dumps(state)))


def save_records(db, key, state, statement, records):
    with db:
        db.executemany(statement, records)
        write_state(db, key, state)


def download_page(db, session, url, filters, *, ascending, state, page_size=PAGE_SIZE):
    while True:
        backoff = read_state(db, "retry") or {}
        limit = min(page_size, backoff.get("limit", page_size))
        delay = backoff.get("retry_at", 0) - time.time()
        if delay > 0:
            time.sleep(delay)
        try:
            page = read_page(session, url, filters, ascending=ascending, cursor=state["cursor"],
                             boundary_ids=state["boundary_ids"], limit=limit)
        except RetryableFetchError as error:
            if isinstance(error, ArchiveTimeout):
                limit = max(10, limit // 2)
            failures = backoff.get("failures", 0) + 1
            minimum = 60 if isinstance(error, RateLimitError) else 15
            delay = max(error.retry_after or 0, min(900, minimum * 2 ** min(6, failures - 1)))
            delay += random.uniform(1, 5)
            with db:
                write_state(db, "retry", {"failures": failures, "retry_at": time.time() + delay, "limit": limit})
            print(f"{error} Retrying the saved page in {delay:.0f}s.", file=sys.stderr, flush=True)
            continue
        if backoff:
            with db:
                db.execute("DELETE FROM state WHERE key = 'retry'")
        return page


def checkpoint_page(state, page):
    state.update(cursor=page.cursor, boundary_ids=page.boundary_ids, finished=page.cursor is None)
    state["records_scanned"] += len(page.records)
    state["pages_fetched"] += 1
    if page.note:
        state["notes"].append(page.note)
