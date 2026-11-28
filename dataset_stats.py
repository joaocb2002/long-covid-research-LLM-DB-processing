import argparse
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from archive_history import read_state
from fetch_posts import includes_phrase, iso_date, positive_int, search_text, subreddit_name


REPORT_START = "<!-- dataset-stats:start -->"
REPORT_END = "<!-- dataset-stats:end -->"


def summarize(db, queries, after):
    scan = read_state(db, "posts:all")
    if after and (not scan or not scan["finished"]):
        scan = read_state(db, f"posts:{after.isoformat()}")
    if not scan:
        scope = f"from {after.isoformat()}" if after else "for the full archive"
        raise ValueError(f"No post checkpoint {scope}. Use the same --after date as your collection run, if set.")

    start = int(datetime.combine(after, datetime.min.time(), timezone.utc).timestamp()) if after else 0
    bounds = (start, scan["before"])
    saved, oldest, latest = db.execute(
        "SELECT count(*), min(created), max(created) FROM posts WHERE created >= ? AND created < ?", bounds
    ).fetchone()
    matches = Counter()
    exclusive = Counter()
    matched_posts = overlapping_posts = bodies = 0
    for (payload,) in db.execute("SELECT payload FROM posts WHERE created >= ? AND created < ?", bounds):
        post = json.loads(payload)
        fields = search_text(post["title"]), search_text(post["body"])
        found = [query for query, phrase in queries.items() if any(includes_phrase(field, phrase) for field in fields)]
        matches.update(found)
        matched_posts += bool(found)
        overlapping_posts += len(found) > 1
        bodies += bool(post["body"].strip())
        if len(found) == 1:
            exclusive[found[0]] += 1

    comment_batches, comment_records, completed_threads = db.execute(
        """SELECT COALESCE(sum(json_extract(value, '$.pages_fetched')), 0),
                  COALESCE(sum(json_extract(value, '$.records_scanned')), 0),
                  count(*) FILTER (WHERE json_extract(value, '$.finished'))
           FROM state
           WHERE key IN (SELECT 'comments:' || id FROM posts WHERE created >= ? AND created < ?)""",
        bounds,
    ).fetchone()
    comments_saved = db.execute(
        """SELECT count(*) FROM comments JOIN posts ON posts.id = comments.post_id
           WHERE posts.created >= ? AND posts.created < ?""",
        bounds,
    ).fetchone()[0]

    return {
        "history_scan_finished": scan["finished"],
        "archive_snapshot_at": scan.get("started_at"),
        "archive_records_scanned": scan["records_scanned"],
        "post_batches_retrieved": scan["pages_fetched"],
        "archive_coverage_notes": scan["notes"],
        "oldest_saved_post_date": utc_date(oldest),
        "newest_saved_post_date": utc_date(latest),
        "posts_saved": saved,
        "posts_with_body_text": bodies,
        "posts_without_body_text": saved - bodies,
        "distinct_matching_posts": matched_posts,
        "sum_of_query_matches": matches.total(),
        "posts_matching_multiple_queries": overlapping_posts,
        "posts_matching_one_query": matched_posts - overlapping_posts,
        "comment_batches_retrieved": comment_batches,
        "comment_records_scanned": comment_records,
        "comments_saved": comments_saved,
        "completed_comment_threads": completed_threads,
        "queries": [
            {"query": query, "matching_posts": matches[query], "matching_this_query_only": exclusive[query]}
            for query in sorted(queries, key=lambda term: (-matches[term], term.casefold()))
        ],
    }


def utc_date(timestamp):
    if timestamp is not None:
        return datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat()
    return None


def export_file_counts(root, queries, snapshot_at, after):
    files = {query: set() for query in queries}
    for path in root.glob("*/*/index.json"):
        index = json.loads(path.read_text(encoding="utf-8"))
        query = index.get("query")
        if query in files and index.get("search", {}).get("archive_snapshot_at") == snapshot_at and index.get("after") == after:
            files[query].update(file.stem for file in path.parent.glob("*.json") if file.name != "index.json")
            files[query].update(item["post_id"] for item in index["results"] if (path.parent / item["file"]).is_file())
    return {query: len(ids) for query, ids in files.items()}


def markdown_report(report, root, post_limit):
    state = "complete" if report["history_scan_finished"] else "in progress"
    rows = report["queries"]
    files = export_file_counts(root, (row["query"] for row in rows), report["archive_snapshot_at"], report["after"])
    lines = ["## Current collection counts", "", f"Updated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}. "
             f"The r/{report['subreddit']} post scan is **{state}**.", "",
             "| Measure | Count |", "|---|---:|"]
    for key, label in (
        ("archive_records_scanned", "Archive records scanned"), ("post_batches_retrieved", "Post batches retrieved"),
        ("posts_saved", "Distinct posts saved"), ("posts_with_body_text", "Saved posts with body text"),
        ("posts_without_body_text", "Saved posts without body text"),
        ("distinct_matching_posts", "Distinct matching posts"), ("sum_of_query_matches", "Sum of query matches"),
        ("posts_matching_one_query", "Posts matching exactly one query"),
        ("posts_matching_multiple_queries", "Posts matching multiple queries"),
        ("comment_batches_retrieved", "Comment batches retrieved"),
        ("comment_records_scanned", "Comment records scanned"), ("comments_saved", "Comments saved"),
        ("completed_comment_threads", "Posts with completed comment retrieval"),
    ):
        lines.append(f"| {label} | {report[key]:,} |")
    if report["oldest_saved_post_date"]:
        lines += ["", f"Saved post dates run from {report['oldest_saved_post_date']} to {report['newest_saved_post_date']} (UTC)."]
    for note in report["archive_coverage_notes"]:
        lines += ["", f"Archive coverage: {note}"]
    lines += ["", "## Matches by query", "", "| Query | Matches | Only this query | Selected for export | Threads exported |",
              "|---|---:|---:|---:|---:|"]
    selected_total = 0
    for row in rows:
        query = row["query"]
        label = query.replace("|", r"\|")
        matched = row["matching_posts"]
        selected = matched if post_limit is None else min(matched, post_limit)
        selected_total += selected
        lines.append(f"| {label} | {matched:,} | {row['matching_this_query_only']:,} | {selected:,} | {files[query]:,} |")
    lines += ["", f"There are **{selected_total:,} selections across queries**. A post counts once in each query it matches. "
                   "Export counts use the exact query labels shown above. Several queries can link to one shared thread file."]
    return "\n".join(lines)


def write_markdown_report(path, report, output_dir, post_limit):
    current = path.read_text(encoding="utf-8") if path.exists() else "# Collection statistics\n"
    before, start, rest = current.partition(REPORT_START)
    if start:
        _, end, after = rest.partition(REPORT_END)
        if not end:
            raise ValueError(f"The end marker for the statistics block is missing in {path}.")
    else:
        before, after = current.rstrip() + "\n\n", "\n"
    block = markdown_report(report, output_dir / report["subreddit"], post_limit)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(f"{before}{REPORT_START}\n\n{block}\n\n{REPORT_END}{after}")
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def update_markdown_report(path, db, subreddit, queries, after, output_dir, post_limit):
    report = {"subreddit": subreddit, "after": after.isoformat() if after else None,
              **summarize(db, {query: search_text(query) for query in queries}, after)}
    write_markdown_report(path, report, output_dir, post_limit)
    print(f"Updated collection counts in {path}", flush=True)


def print_report(report):
    status = "finished" if report["history_scan_finished"] else "incomplete"
    print(f"r/{report['subreddit']} archive scan: {status}")
    oldest, newest = report["oldest_saved_post_date"], report["newest_saved_post_date"]
    if oldest:
        print(f"Saved post dates (UTC): {oldest} to {newest}")
    for key, label in (
        ("archive_records_scanned", "Archive records scanned"),
        ("post_batches_retrieved", "Post batches retrieved"),
        ("posts_saved", "Posts saved"),
        ("posts_with_body_text", "Posts with body text"),
        ("posts_without_body_text", "Posts without body text"),
        ("distinct_matching_posts", "Distinct matching posts"),
        ("sum_of_query_matches", "Sum of query matches"),
        ("posts_matching_multiple_queries", "Posts matching multiple queries"),
        ("posts_matching_one_query", "Posts matching one query"),
        ("comment_batches_retrieved", "Comment batches retrieved"),
        ("comment_records_scanned", "Comment records scanned"),
        ("comments_saved", "Comments saved"),
        ("completed_comment_threads", "Completed comment threads"),
    ):
        print(f"{label}: {report[key]:,}")
    for note in report["archive_coverage_notes"]:
        print(f"Archive coverage: {note}")

    width = max(len("Query"), *(len(row["query"]) for row in report["queries"]))
    print(f"\n{'Query':<{width}}  {'Matches':>10}  {'Only this query':>15}")
    for row in report["queries"]:
        print(f"{row['query']:<{width}}  {row['matching_posts']:>10,}  {row['matching_this_query_only']:>15,}")


def main():
    parser = argparse.ArgumentParser(description="Report scan, overlap, and comment counts from the local archive checkpoint.")
    parser.add_argument("subreddit", type=subreddit_name, help="name or r/name")
    parser.add_argument("--queries-file", type=Path, default=Path("backfill_queries.txt"))
    parser.add_argument("--output-dir", type=Path, default=Path("exports"), help="collector's export root")
    parser.add_argument("--after", type=iso_date, help="the collector's start date if one was set")
    parser.add_argument("--limit", type=positive_int, help="use the collector's export cap if one was set explicitly")
    format_group = parser.add_mutually_exclusive_group()
    format_group.add_argument("--json", action="store_true", help="write a JSON report to stdout")
    format_group.add_argument("--update-markdown", type=Path, help="refresh the counts in a Markdown report")
    args = parser.parse_args()

    queries_file = args.queries_file.expanduser()
    path = args.output_dir.expanduser() / args.subreddit / ".archive-dataset" / "dataset.sqlite3"
    try:
        queries = {line.strip(): search_text(line) for line in queries_file.read_text(encoding="utf-8").splitlines()
                   if line.strip()}
        if not queries or not all(queries.values()):
            raise ValueError(f"Each query in {queries_file} needs at least one word or number.")
        if not path.is_file():
            raise ValueError(f"Database not found: {path}")
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            report = {"subreddit": args.subreddit, "queries_file": str(queries_file),
                      "after": args.after.isoformat() if args.after else None, **summarize(db, queries, args.after)}
        if args.update_markdown:
            write_markdown_report(args.update_markdown.expanduser(), report, args.output_dir.expanduser(), args.limit)
            print(f"Updated collection counts in {args.update_markdown}")
            return 0
    except (OSError, ValueError, sqlite3.Error) as error:
        print(error, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
