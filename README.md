# long-covid-research-LLM-DB-processing

A snapshot of posts and comments from r/covidlonghaulers, with a Python collector for repeating the collection workflow. The November 2026 dataset has **17,140 unique posts**, **364,009 comments**, and **32,401 distinct author IDs** across posts and comments.

## Use the dataset

Start with [exports/README.md](exports/README.md) for the file layout, identifiers, and counts by query. Each thread lives in one JSON file. The query indexes keep the rank for each match and point back to the shared thread. Query terms are in [backfill_queries.txt](backfill_queries.txt).

The included snapshot can be analyzed offline. It covers selected posts dated July 2020 through November 2026. The export includes usernames, Reddit links, and personal health narratives. [Collection stats](COLLECTION_STATS.md) · [Collection methodology](PIPELINE.md)

## Reproduce the collection workflow

Use **Python 3.10+** on Linux or macOS. On Ubuntu or Debian, install `python3-venv` if the system Python lacks `venv` support. From the repository root, create a new environment and run the offline tests.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -v
```

Run the collector against Arctic Shift. The following command writes to `work/` so the included snapshot stays available for comparison. Edit the query list or repeat `--query 'search term'` to supply your own terms.

```bash
.venv/bin/python -u collect_threads.py r/covidlonghaulers --archive --comprehensive \
  --queries-file backfill_queries.txt --include-usernames \
  --output-dir work --stats-file work/COLLECTION_STATS.md
```

The collector saves each page and its checkpoint together. Press **Ctrl+C** to stop. Run the same command again to pick up where you left off, using the same output folder. New runs depend on what Arctic Shift serves at the time. The archived JSON files in this repository are the fixed November 2026 snapshot.

For a smaller search, use `collect_threads.py --help` and omit `--comprehensive`. For a list of posts in JSONL or plain text, or to parse saved Old Reddit HTML, use `fetch_posts.py --help`. The archived collector uses no Reddit credentials. Live Reddit mode requires a token from an approved client in `REDDIT_ACCESS_TOKEN`. [Arctic Shift API](https://github.com/ArthurHeitmann/arctic_shift/blob/master/api/README.md)

To compute collection counts from a locally collected SQLite database, run:

```bash
.venv/bin/python dataset_stats.py r/covidlonghaulers --output-dir work
```

The hidden SQLite cache contains a broader set of posts, saved comments, and the key for generating stable author IDs. The repository contains the finalized export and its indexes. Keep the local cache if you want to add queries without downloading the post history again.

## License and dataset attribution

The [Unlicense](LICENSE) covers the original project code and documentation. The dataset contains third-party posts and comments from Reddit, collected through Arctic Shift. The project grants no license to that third-party content.
