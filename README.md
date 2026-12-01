# long-covid-research-LLM-DB-processing

A snapshot of posts and comments from r/covidlonghaulers, with a Python collector for repeating the collection workflow. The November 2026 dataset has **17,140 unique posts**, **364,009 comments**, and **32,401 distinct author IDs** across posts and comments.

## Start here

| What you want to do | Where to start |
| --- | --- |
| Analyze the published threads offline | [Dataset layout, fields, and example](exports/README.md) |
| Review the collection and selection rules | [Collection protocol](PIPELINE.md) |
| Check counts and decisions from the original run | [Collection statistics](COLLECTION_STATS.md) |
| Reuse or change the search phrases | [Query list](backfill_queries.txt) |

The published export is pinned to Git commit `8b6ddfe3`. It includes usernames where available, Reddit links, and personal health narratives.

## Reproduce the collection workflow

Use **Python 3.10+** on Linux or macOS. On Ubuntu or Debian, install `python3-venv` if the system Python lacks `venv` support. From the repository root, create a new environment and run the offline tests.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -v
```

This command repeats the published collection settings against the archive available today and writes into Git-ignored `work/`.

```bash
.venv/bin/python -u collect_threads.py r/covidlonghaulers --archive --comprehensive \
  --queries-file backfill_queries.txt --include-usernames \
  --output-dir work --stats-file work/COLLECTION_STATS.md
```

Supply custom terms in a UTF-8 file with one phrase per line, or replace `--queries-file backfill_queries.txt` with repeated `--query 'search phrase'` flags. Comprehensive mode requires at least one query. Omit `--include-usernames` to omit the `author` and `reddit_author_id` fields from your JSON export.

The collector runs in the foreground. Press **Ctrl+C** to stop and rerun the same command to resume from the last saved page. Keep the output directory and settings. A new output directory starts a fresh archive scan. [Checkpoint and retry rules](PIPELINE.md#5-checkpoints-and-retries)

For a smaller archive thread search, omit `--comprehensive` and `--stats-file`. To export posts as JSONL or plain text, search without a term, or import saved Old Reddit HTML, use `fetch_posts.py --help`. Both scripts use Arctic Shift with `--archive` and require no Reddit credentials in that mode. Live Reddit mode uses the `REDDIT_ACCESS_TOKEN` environment variable.

To compute collection counts from a locally collected SQLite database, run:

```bash
.venv/bin/python dataset_stats.py r/covidlonghaulers --output-dir work
```

Pass the same `--queries-file` and `--after` to the stats command if you changed them. If you supplied terms with `--query`, put them in a one-phrase-per-line file for the stats command. To write a Markdown report, add `--update-markdown work/COLLECTION_STATS.md` and pass `--limit` if you capped posts per query.

## What can be reproduced

A clone is sufficient to repeat analyses of the published 17,140 threads, check the existing query groups, or import them into an analysis database. The original November 2026 SQLite checkpoint is local. It contains 102,510 retained posts, including posts outside the 11 published query groups, plus the downloaded comments, resume state, and the author-ID key. Starting a fresh run repeats the protocol against the archive available at run time, so results can change.

On the collection machine, point `--output-dir` to `exports` and supply new phrases to reuse the original checkpoint. The collector writes new indexes and any newly selected thread files there, and fetches comments only when it has no completed copy. Use a separate report path if you pass `--stats-file`. [Working files and identifiers](exports/README.md)

## License and dataset attribution

The [Unlicense](LICENSE) covers the original project code and documentation. The dataset contains third-party posts and comments from Reddit, collected through Arctic Shift. The project grants no license to that third-party content.
