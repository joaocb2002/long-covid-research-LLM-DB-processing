import argparse
import hashlib
import heapq
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import time
import unicodedata
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests

from archive_history import PAGE_SIZE, checkpoint_page, download_page, load_state, open_checkpoint, read_state, save_records
from dataset_stats import update_markdown_report
from fetch_posts import (
    ARCHIVE_POSTS,
    OAUTH_REDDIT,
    USER_AGENT,
    ArchiveTimeout,
    FetchError,
    RateLimitError,
    RedditAccessError,
    api_posts,
    configure_reddit_session,
    get_archive_records,
    get_json,
    includes_phrase,
    iso_date,
    matches_query,
    normalize_posts,
    positive_int,
    search_text,
    subreddit_name,
    utc_timestamp,
)


ARCHIVE_COMMENTS = ARCHIVE_POSTS.replace("/posts/search", "/comments/tree")
ARCHIVE_COMMENT_SEARCH = ARCHIVE_POSTS.replace("/posts/search", "/comments/search")
ID = re.compile(r"[a-z0-9]+")
UNAVAILABLE = {"[removed]", "[deleted]"}
STOP_ERRORS = (RateLimitError, RedditAccessError)
REQUEST_DELAY = 1.5
PREVIOUS_DEFAULT_POST_LIMIT = 5000


def archive_candidates(session, subreddit, query, after, scan_limit):
    start = after.isoformat()
    params = {"subreddit": subreddit, "query": query, "after": start, "sort": "desc"}
    notes = []
    scanned = 0
    posts = {}
    local_search = False
    while scanned < scan_limit:
        params["limit"] = min(100, scan_limit - scanned)
        try:
            page = get_archive_records(session, params)
        except ArchiveTimeout as error:
            if not scanned and not local_search:
                local_search = True
                params = {"subreddit": subreddit, "sort": "desc"}
                note = "Archive keyword search timed out. Searching recent archived posts locally."
                notes.append(note)
                print(note, file=sys.stderr)
                time.sleep(REQUEST_DELAY)
                continue
            if not scanned:
                raise
            notes.append(str(error))
            print(f"{error} Using the candidates already fetched.", file=sys.stderr)
            break
        if not page:
            break

        scanned += len(page)
        for post in normalize_posts(page, subreddit, "arctic-shift", thread_metadata=True):
            if local_search and (
                not post["created_at"] or post["created_at"][:10] < start
                or not matches_query(post["title"], post["body"], query)
            ):
                continue
            posts.setdefault(post["id"], post)

        timestamps = [row["created_utc"] for row in page if isinstance(row.get("created_utc"), (int, float))]
        if not timestamps or len(page) < params["limit"] or scanned >= scan_limit:
            break
        # Archive pages use a timestamp cursor, so the next page must move backwards.
        cursor = min(timestamps)
        if utc_timestamp(cursor)[:10] < start or cursor >= params.get("before", float("inf")):
            break
        params["before"] = cursor
        time.sleep(REQUEST_DELAY)

    if scanned >= scan_limit:
        notes.append("Reached the archive scan limit.")

    ranked = rank_posts(posts.values(), query)
    method = "archive_recent_phrase" if local_search else "archive_keyword_relevance"
    return ranked, {"method": method, "records_scanned": scanned, "notes": notes}


def rank_posts(posts, query):
    terms = set(re.findall(r"\w+", query.casefold()))
    def relevance(post):
        title, body = post["title"], post["body"]
        return (matches_query(title, "", query), matches_query(body, "", query),
                len(terms.intersection(re.findall(r"\w+", title.casefold()))),
                len(terms.intersection(re.findall(r"\w+", body.casefold()))), post["created_at"] or "")
    return sorted(posts, key=relevance, reverse=True)


def page_state(cursor=None):
    return {"cursor": cursor, "boundary_ids": [], "finished": False,
            "records_scanned": 0, "pages_fetched": 0, "notes": []}


def scan_history(session, args, db, key, state, secret):
    filters = {"subreddit": args.subreddit}
    if args.after:
        filters["after"] = args.after.isoformat()
    while not state["finished"]:
        page = download_page(db, session, ARCHIVE_POSTS, filters, ascending=False, state=state)
        timestamps = {row["id"]: row["created_utc"] for row in page.records}
        records = []
        for post in normalize_posts(page.records, args.subreddit, "arctic-shift", thread_metadata=True):
            post_id = post["id"]
            if not ID.fullmatch(post_id):
                raise FetchError("The source returned an invalid post ID.")
            post["reddit_id"] = f"t3_{post_id}"
            add_author_id(post, secret)
            records.append((post_id, timestamps[post_id], json.dumps(post, ensure_ascii=False)))
        checkpoint_page(state, page)
        save_records(db, key, state, "INSERT OR IGNORE INTO posts VALUES (?, ?, ?)", records)
        if state["pages_fetched"] % 10 == 0 or state["finished"]:
            print(f"Archive history scanned: {state['records_scanned']:,} posts.", flush=True)


def comment_nodes(nodes):
    stack = list(reversed(nodes))
    while stack:
        node = stack.pop()
        kind = node.get("kind")
        data = node.get("data")
        if kind not in {"t1", "more"} or not isinstance(data, dict):
            raise FetchError("The source returned an unexpected comment tree.")
        yield kind, data
        replies = data.get("replies")
        if isinstance(replies, dict):
            replies = replies.get("data", {}).get("children")
        if isinstance(replies, list):
            stack.extend(reversed(replies))


def comment_fields(raw, post, usernames):
    comment_id = raw.get("id")
    body = raw.get("body")
    if not isinstance(comment_id, str) or not ID.fullmatch(comment_id):
        return None
    if not isinstance(body, str) or not body or body in UNAVAILABLE:
        return None
    comment = {
        "id": comment_id,
        "parent_id": raw.get("parent_id"),
        "body": body,
        "permalink": f"{post['permalink'].rstrip('/')}/{comment_id}/",
        "created_at": utc_timestamp(raw.get("created_utc")),
        "score": raw.get("score"),
        "is_submitter": raw.get("is_submitter"),
        "depth": raw.get("depth"),
    }
    if usernames:
        comment["author"] = available_author(raw.get("author"))
    return comment


def available_author(value):
    return value if isinstance(value, str) and value and value not in UNAVAILABLE else None


def add_author_id(record, secret):
    author = available_author(record.get("author"))
    record["author"] = author
    record["author_id"] = None
    if author:
        record["author_id"] = hmac.new(secret, author.casefold().encode("utf-8"), hashlib.sha256).hexdigest()
    else:
        record["reddit_author_id"] = None


def output_record(record, usernames):
    if usernames:
        return record
    return {key: value for key, value in record.items() if key not in {"author", "reddit_author_id"}}


def initial_comments(session, post, limit):
    if post["source"] == "arctic-shift":
        payload = get_json(session, ARCHIVE_COMMENTS, {"link_id": post["id"], "limit": limit}, "Arctic Shift")
        if isinstance(payload, dict) and isinstance(payload.get("data"), list):
            return payload["data"]
    else:
        url = f"{OAUTH_REDDIT}/r/{post['subreddit']}/comments/{post['id']}"
        params = {"sort": "confidence", "limit": min(limit, 500), "raw_json": "1"}
        payload = get_json(session, url, params, "Reddit")
        try:
            nodes = payload[1]["data"]["children"]
        except (KeyError, IndexError, TypeError) as error:
            raise FetchError("Reddit returned an unexpected comment listing.") from error
        if isinstance(nodes, list):
            return nodes
    raise FetchError("The source returned an unexpected comment listing.")


def more_comments(session, post_id, batch):
    params = {"link_id": f"t3_{post_id}", "children": ",".join(batch), "sort": "confidence",
              "api_type": "json", "raw_json": "1"}
    payload = get_json(session, f"{OAUTH_REDDIT}/api/morechildren", params, "Reddit")
    try:
        result = payload["json"]
        if not result["errors"] and isinstance(result["data"]["things"], list):
            return result["data"]["things"]
    except (KeyError, TypeError):
        pass
    raise FetchError("Reddit did not return the requested additional comments.")


def collect_comments(session, post, limit, usernames):
    comments = {}
    pending = deque()
    requested = set()
    incomplete = False
    try:
        time.sleep(REQUEST_DELAY)
        nodes = initial_comments(session, post, limit)
        while True:
            for kind, raw in comment_nodes(nodes):
                if kind == "more":
                    children = raw.get("children") or []
                    if post["source"] == "arctic-shift" or not children:
                        incomplete = True
                    else:
                        for child in children:
                            if ID.fullmatch(child) and child not in requested and child not in comments:
                                requested.add(child)
                                pending.append(child)
                else:
                    comment = comment_fields(raw, post, usernames)
                    if comment and comment["id"] not in comments:
                        if len(comments) == limit:
                            return list(comments.values()), True, None
                        comments[comment["id"]] = comment
            if not pending or len(comments) >= limit:
                count = post.get("comment_count")
                fewer_than_reported = isinstance(count, int) and len(comments) < count
                return list(comments.values()), incomplete or bool(pending) or fewer_than_reported, None

            batch = [pending.popleft() for _ in range(min(len(pending), 100, limit - len(comments)))]
            time.sleep(REQUEST_DELAY)
            nodes = more_comments(session, post["id"], batch)
            returned = {raw.get("id") for kind, raw in comment_nodes(nodes) if kind == "t1"}
            incomplete = incomplete or not set(batch).issubset(returned)
    except FetchError as error:
        return list(comments.values()), True, error


def archive_thread(session, db, post, secret, usernames):
    post_id = post["id"]
    key = f"comments:{post_id}"
    state = load_state(db, key, page_state())
    reported = post.get("comment_count")
    while not state["finished"]:
        page_size = PAGE_SIZE
        if state["cursor"] is None and isinstance(reported, int) and 0 <= reported < 50:
            page_size = 25 if reported < 25 else 50
        page = download_page(db, session, ARCHIVE_COMMENT_SEARCH, {"link_id": post_id},
                             ascending=True, state=state, page_size=page_size)
        records = []
        for row in page.records:
            comment = comment_fields(row, post, usernames=True)
            if comment:
                comment.update(reddit_id=f"t1_{comment['id']}", post_id=post_id,
                               reddit_author_id=row.get("author_fullname"),
                               edited_at=utc_timestamp(row.get("edited")),
                               archive_retrieved_at=utc_timestamp(row.get("retrieved_on")))
                add_author_id(comment, secret)
                records.append((post_id, comment["id"], row["created_utc"], json.dumps(comment, ensure_ascii=False)))
        checkpoint_page(state, page)
        save_records(db, key, state, "INSERT OR IGNORE INTO comments VALUES (?, ?, ?, ?)", records)
    rows = db.execute("SELECT payload FROM comments WHERE post_id = ? ORDER BY created, id", (post_id,))
    comments = [output_record(json.loads(row[0]), usernames) for row in rows]
    incomplete = bool(state["notes"]) or (isinstance(reported, int) and len(comments) < reported)
    return comments, incomplete, state["notes"]


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def atomic_json(path, value, *, durable=False):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(value, output, ensure_ascii=False, indent=2)
            output.write("\n")
            if durable:
                output.flush()
                os.fsync(output.fileno())
            output.close()
            temp.replace(path)
            if durable:
                sync_directory(path.parent)
        finally:
            temp.unlink(missing_ok=True)


def query_folder(query):
    ascii_query = unicodedata.normalize("NFKD", query).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_query.lower()).strip("-")[:72] or "query"
    if query != slug and query.lower().replace(" ", "-") != slug:
        slug += "-" + hashlib.sha256(query.encode("utf-8")).hexdigest()[:8]
    return slug


def export_query(session, args, query, started):
    if args.archive:
        posts, search = archive_candidates(session, args.subreddit, query, args.after, args.scan_limit)
    else:
        posts = api_posts(session, args.subreddit, query, args.limit, thread_metadata=True)
        search = {"method": "reddit_relevance"}
    return export_results(session, args, query, started, posts, search)


def run_folder(args, query, started):
    return args.output_dir / args.subreddit / query_folder(query) / started.strftime("%Y%m%dT%H%M%S.%fZ")


def export_results(session, args, query, started, posts, search):
    folder = run_folder(args, query, started)
    folder.mkdir(parents=True, exist_ok=True)
    index = {
        "subreddit": args.subreddit,
        "query": query,
        "source": "arctic-shift" if args.archive else "reddit",
        "search": search,
        "after": args.after.isoformat() if args.after else None,
        "collected_at": started.isoformat(),
        "post_limit": args.limit,
        "comment_limit": args.comment_limit,
        "include_usernames": args.include_usernames,
        "matching_posts_fetched": len(posts),
        "status": "partial",
        "results": [],
    }
    had_comment_errors = False
    selected = posts[:args.limit]
    print(f"{query!r}: preparing {len(selected)} threads in {folder}", flush=True)
    try:
        for rank, post in enumerate(selected, 1):
            if not ID.fullmatch(post["id"]):
                raise FetchError("The source returned an invalid post ID.")
            post = output_record(post, args.include_usernames)
            if args.include_usernames:
                post["author"] = available_author(post.get("author"))
            comments, incomplete, error = collect_comments(session, post, args.comment_limit, args.include_usernames)
            filename = f"{post['id']}.json"
            thread = {
                "rank": rank,
                "query": query,
                "post": post,
                "comments": comments,
                "comments_may_be_incomplete": incomplete,
                "comments_error": str(error) if error else None,
            }
            atomic_json(folder / filename, thread)
            index["results"].append({"rank": rank, "post_id": post["id"], "file": filename,
                                     "comments_saved": len(comments), "comments_may_be_incomplete": incomplete})
            if error:
                had_comment_errors = True
                print(f"Post {post['id']}: {error}", file=sys.stderr)
                if isinstance(error, STOP_ERRORS):
                    raise error
        index["status"] = "finished_with_comment_errors" if had_comment_errors else "finished"
    finally:
        atomic_json(folder / "index.json", index)
    print(f"Saved {len(index['results'])} threads to {folder / 'index.json'}")
    return had_comment_errors


def dataset_matches(db, query, scan, after, limit):
    phrase = search_text(query)
    start = int(datetime.combine(after, datetime.min.time(), timezone.utc).timestamp()) if after else 0
    rows = db.execute("SELECT payload FROM posts WHERE created >= ? AND created < ?", (start, scan["before"]))
    count = 0

    def matches():
        nonlocal count
        for (payload,) in rows:
            post = json.loads(payload)
            title = includes_phrase(search_text(post["title"]), phrase)
            body = includes_phrase(search_text(post["body"]), phrase)
            if title or body:
                count += 1
                rank = (title, body, post["created_at"], post["id"])
                yield rank, post

    if limit is None:
        ranked = sorted(matches(), key=lambda item: item[0], reverse=True)
    else:
        ranked = heapq.nlargest(limit, matches(), key=lambda item: item[0])
    return [post for _, post in ranked], count


def dataset_export_folder(args, db, query, scan):
    after = args.after.isoformat() if args.after else None
    settings = [query, after, scan["started_at"], args.limit, args.include_usernames]
    digest = hashlib.sha256(json.dumps(settings).encode("utf-8")).hexdigest()[:16]
    key = f"export:{digest}"
    base = args.output_dir / args.subreddit / query_folder(query)

    def folder(run, folder_digest):
        stamp = datetime.fromisoformat(run["started_at"]).strftime("%Y%m%dT%H%M%S.%fZ")
        return base / f"{stamp}-{folder_digest[:8]}"

    initial = {"started_at": datetime.now(timezone.utc).isoformat()}
    if args.limit is None and read_state(db, key) is None:
        settings[3] = PREVIOUS_DEFAULT_POST_LIMIT
        old_digest = hashlib.sha256(json.dumps(settings).encode("utf-8")).hexdigest()[:16]
        old_run = read_state(db, f"export:{old_digest}")
        if old_run:
            old_index = folder(old_run, old_digest) / "index.json"
            if old_index.is_file():
                old_count = json.loads(old_index.read_text(encoding="utf-8"))["matching_posts_fetched"]
                if old_count <= PREVIOUS_DEFAULT_POST_LIMIT:
                    initial = {**old_run, "folder_digest": old_digest}
    run = load_state(db, key, initial)
    return run, folder(run, run.get("folder_digest", digest))


def shared_thread_directory(args, scan):
    scope = [scan["started_at"], args.include_usernames]
    digest = hashlib.sha256(json.dumps(scope).encode("utf-8")).hexdigest()[:16]
    directory = args.output_dir / args.subreddit / "threads" / digest
    directory.mkdir(parents=True, exist_ok=True)
    sync_directory(directory.parent)
    sync_directory(directory.parent.parent)
    return directory


def thread_index_entry(folder, path, post_id, rank, thread):
    return {"rank": rank, "post_id": post_id, "file": os.path.relpath(path, folder),
            "comments_saved": len(thread["comments"]),
            "comments_may_be_incomplete": thread["comments_may_be_incomplete"]}


def migrate_legacy_exports(args, scan, shared):
    root = args.output_dir / args.subreddit
    migrated = 0
    for index_path in root.glob("*/*/index.json"):
        index = json.loads(index_path.read_text(encoding="utf-8"))
        if (index.get("search", {}).get("archive_snapshot_at") != scan["started_at"]
                or index.get("include_usernames") != args.include_usernames):
            continue
        folder = index_path.parent
        entries = {item["post_id"]: item for item in index["results"]}
        old_files = []
        for path in sorted(folder.glob("*.json")):
            if path == index_path or path.is_symlink() or not ID.fullmatch(path.stem):
                continue
            thread = json.loads(path.read_text(encoding="utf-8"))
            if (thread.get("query") != index["query"] or thread.get("post", {}).get("id") != path.stem
                    or not isinstance(thread.get("rank"), int) or thread.get("comments_error")):
                continue
            rank = thread.pop("rank")
            thread.pop("query")
            target = shared / path.name
            if target.is_file():
                with target.open(encoding="utf-8") as existing:
                    if json.load(existing) != thread:
                        continue
                    os.fsync(existing.fileno())
            else:
                atomic_json(target, thread, durable=True)
            entries[path.stem] = thread_index_entry(folder, target, path.stem, rank, thread)
            old_files.append(path)
        if old_files:
            index["results"] = sorted(entries.values(), key=lambda item: item["rank"])
            sync_directory(shared)
            atomic_json(index_path, index, durable=True)
            for path in old_files:
                path.unlink()
            migrated += len(old_files)
    if migrated:
        print(f"Moved {migrated:,} existing thread exports into the shared store.", flush=True)


def export_dataset_query(session, args, db, query, scan, secret, shared):
    after = args.after.isoformat() if args.after else None
    run, folder = dataset_export_folder(args, db, query, scan)
    folder.mkdir(parents=True, exist_ok=True)
    index_path = folder / "index.json"
    previous = {}
    if index_path.is_file():
        previous = json.loads(index_path.read_text(encoding="utf-8"))
        if previous.get("status") == "finished" and all((folder / item["file"]).is_file() for item in previous["results"]):
            if previous.get("post_limit") != args.limit:
                previous["post_limit"] = args.limit
                atomic_json(index_path, previous)
            print(f"{query!r}: {len(previous['results']):,} threads already exported to {index_path}", flush=True)
            return

    posts, count = dataset_matches(db, query, scan, args.after, args.limit)
    index = {
        "subreddit": args.subreddit, "query": query, "source": "arctic-shift",
        "search": {"method": "archive_history_local_phrase", "records_scanned": scan["records_scanned"],
                   "notes": scan["notes"], "archive_snapshot_at": scan["started_at"]},
        "after": after, "collected_at": run["started_at"], "post_limit": args.limit, "comment_limit": None,
        "include_usernames": args.include_usernames, "matching_posts_fetched": count,
        "status": "partial", "results": [],
    }
    saved = {item["post_id"]: item for item in previous.get("results", [])}
    print(f"{query!r}: {count:,} matches, exporting {len(posts):,} threads to {folder}", flush=True)
    try:
        for rank, post in enumerate(posts, 1):
            post_id = post["id"]
            filename = f"{post_id}.json"
            prior = saved.get(post_id)
            if prior and prior["rank"] == rank and (folder / prior["file"]).is_file():
                index["results"].append(prior)
                continue
            path = shared / filename
            if path.is_file():
                thread = json.loads(path.read_text(encoding="utf-8"))
            else:
                comments, incomplete, notes = archive_thread(session, db, post, secret, args.include_usernames)
                thread = {"post": output_record(post, args.include_usernames), "comments": comments,
                          "comments_may_be_incomplete": incomplete, "comments_notes": notes, "comments_error": None}
                atomic_json(path, thread)
            index["results"].append(thread_index_entry(folder, path, post_id, rank, thread))
            if rank % 25 == 0:
                atomic_json(index_path, index)
                print(f"{query!r}: {rank:,}/{len(posts):,} threads saved.", flush=True)
        index["status"] = "finished"
    finally:
        atomic_json(index_path, index)
    print(f"Saved {len(index['results']):,} threads to {index_path}", flush=True)


def backfill(session, args, queries):
    path = args.output_dir / args.subreddit / ".archive-dataset" / "dataset.sqlite3"
    now = datetime.now(timezone.utc)
    before = int(now.timestamp()) + 1
    with open_checkpoint(path) as db:
        secret = bytes.fromhex(load_state(db, "author_key", secrets.token_hex(32)))
        full_scan = read_state(db, "posts:all")
        if args.after and full_scan and full_scan["finished"]:
            scan = full_scan
        else:
            key = f"posts:{args.after.isoformat()}" if args.after else "posts:all"
            scan = load_state(db, key, {**page_state(before), "started_at": now.isoformat(), "before": before})
            print(f"Archive checkpoint: {path} ({scan['records_scanned']:,} posts already scanned)", flush=True)
            scan_history(session, args, db, key, scan, secret)
        shared = shared_thread_directory(args, scan)
        migrate_legacy_exports(args, scan, shared)
        if args.stats_file:
            update_markdown_report(args.stats_file, db, args.subreddit, queries, args.after,
                                   args.output_dir, args.limit)
        for query in queries:
            export_dataset_query(session, args, db, query, scan, secret, shared)
        if args.stats_file:
            update_markdown_report(args.stats_file, db, args.subreddit, queries, args.after,
                                   args.output_dir, args.limit)
    return 0


def main():
    parser = argparse.ArgumentParser(description="Search a subreddit and export ranked post and comment threads as JSON.")
    parser.add_argument("subreddit", type=subreddit_name, help="name or r/name")
    parser.add_argument("--query", action="append", default=[], help="search term or phrase (repeatable)")
    parser.add_argument("--queries-file", type=Path, help="UTF-8 file with one search query per line")
    parser.add_argument("--archive", action="store_true", help="use Arctic Shift instead of approved Reddit OAuth")
    parser.add_argument("--comprehensive", action="store_true", help="archive only: resume a full history scan and page through comments")
    parser.add_argument("--after", type=iso_date, help="archive only: start date (30 days ago in regular mode)")
    parser.add_argument("--scan-limit", type=positive_int, help="archive only: candidate records per query (default: at least 100)")
    parser.add_argument("--limit", type=positive_int, help="maximum threads per query (25 regular, all matches comprehensive)")
    parser.add_argument("--comment-limit", type=positive_int, help="maximum comments per thread (100 in regular mode)")
    parser.add_argument("--include-usernames", action="store_true", help="include available post and comment authors")
    parser.add_argument("--output-dir", type=Path, default=Path("exports"), help="export root (default: exports/)")
    parser.add_argument("--stats-file", type=Path, help="update this Markdown report at the start and end of export")
    args = parser.parse_args()

    raw_queries = args.query
    if args.queries_file:
        try:
            raw_queries += [line for line in args.queries_file.expanduser().read_text(encoding="utf-8").splitlines()
                            if line.strip()]
        except (OSError, UnicodeError) as error:
            parser.error(f"could not read search queries: {error}")
    queries = list(dict.fromkeys(query.strip() for query in raw_queries))
    if not queries or not all(queries):
        parser.error("provide at least one nonempty search query with --query or --queries-file")
    if not args.archive and (args.after or args.scan_limit or args.comprehensive):
        parser.error("--after, --scan-limit, and --comprehensive require --archive")
    if args.comprehensive:
        if args.scan_limit is not None or not all(map(search_text, queries)):
            parser.error("--comprehensive uses every archive page and requires queries with words or numbers")
        if args.comment_limit is not None:
            parser.error("--comprehensive collects comments without a comment limit")
    else:
        if args.stats_file:
            parser.error("--stats-file requires --comprehensive")
        args.limit = args.limit or 25
        args.comment_limit = args.comment_limit or 100
    if args.archive and not args.comprehensive:
        args.after = args.after or (datetime.now(timezone.utc).date() - timedelta(days=30))
        args.scan_limit = args.scan_limit or max(100, args.limit)
        if args.comment_limit > 25000:
            parser.error("Arctic Shift supports up to 25000 comments per thread")
    args.output_dir = args.output_dir.expanduser()
    if args.stats_file:
        args.stats_file = args.stats_file.expanduser()

    try:
        with requests.Session() as session:
            if args.archive:
                session.headers.update({"User-Agent": USER_AGENT})
                if args.comprehensive:
                    return backfill(session, args, queries)
            else:
                configure_reddit_session(session)
            had_errors = False
            for number, query in enumerate(queries):
                if number:
                    time.sleep(REQUEST_DELAY)
                try:
                    had_errors = export_query(session, args, query, datetime.now(timezone.utc)) or had_errors
                except STOP_ERRORS:
                    raise
                except FetchError as error:
                    print(f"{query!r}: {error}", file=sys.stderr)
                    had_errors = True
        return int(had_errors)
    except KeyboardInterrupt:
        print("Stopped. Any completed pages and thread files are on disk.", file=sys.stderr)
        return 130
    except (FetchError, OSError, sqlite3.Error, ValueError) as error:
        print(error, file=sys.stderr)
        return 78 if args.comprehensive else 1


if __name__ == "__main__":
    sys.exit(main())
