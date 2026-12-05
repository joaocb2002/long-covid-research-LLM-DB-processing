# Archive collection protocol

This protocol describes `collect_threads.py --archive --comprehensive`, the mode used for the published r/covidlonghaulers dataset. [Commands](docs/reproducibility.md#collection-workflow) · [Original run and counts](COLLECTION_STATS.md)

The finished thread exports are the input to the [symptom extraction and counting methods](docs/analysis-methods.md).

## 1. Inputs and scan scope

The inputs are a subreddit and a list of search phrases. The scan starts at a UTC cutoff set when the checkpoint is first created and works backward through Arctic Shift's `/api/posts/search` in pages of up to 100 records. By default it goes as far back as the archive returns data. An optional `--after YYYY-MM-DD` sets the lower date bound. The original run used the [11 published phrases](backfill_queries.txt) and had no lower date bound or post or comment cap.

Pages recheck the last timestamp to pick up other records from the same second. IDs repeated at that boundary are removed before counting scanned records. If a single second fills the page and the cursor cannot advance, the collector moves past that second and records a possible coverage gap. Pages with an invalid shape, a non-string ID, or a missing or nonnumeric timestamp stop the run. [Pagination and validation](archive_history.py#L24)

## 2. Retain and select posts

The collector skips a post if its removal category is set, its body is exactly `[removed]` or `[deleted]`, its title or ID is empty, or it belongs to another subreddit. It keeps posts with an empty body. An invalid Reddit ID on an otherwise eligible post stops the run. SQLite stores one record per post ID. [Post filtering](fetch_posts.py#L238) · [Saving posts](collect_threads.py#L124)

After the scan, Python case-folds and splits the query, title, and body into sequences of letters and numbers. It checks for the same consecutive whole words within either field. For example, `fight or flight` and `fight-or-flight` give identical matches. Ranking sorts by title match, then body match, then newest creation time, then descending post ID for ties. Every match is selected unless `--limit` caps the number per query. [Phrase normalization](fetch_posts.py#L285) · [Matching and ranking](collect_threads.py#L400)

## 3. Fetch comments and export threads

For each selected post, the collector pages through Arctic Shift's `/api/comments/search` in ascending creation time, one post ID per request. It checks posts that report zero comments. The first page requests up to 25 comments for reported counts of 0–24, up to 50 for 25–49, and up to 100 otherwise. Subsequent pages request up to 100. Pagination stops when the archive returns fewer rows than requested. The reported count only sets the initial page size and helps flag possible gaps. [Comment collection](collect_threads.py#L273)

After page validation, the collector skips comments with an invalid ID, an empty or non-string body, or a body exactly equal to `[removed]` or `[deleted]`. SQLite keeps one copy per post ID and comment ID. The JSON preserves each reply's parent ID. A thread is flagged for possible gaps if pagination records a coverage note or the saved count is below the post's reported count.

The collector reuses existing thread files within the same archive snapshot and username setting. If a thread file needs rebuilding, completed comments are read from SQLite. Each query writes its own ranked index of references. [Export layout](exports/README.md#file-layout)

## 4. Author identifiers

The collector assigns `author_id` using HMAC-SHA256 on the case-folded username and a random 32-byte key stored in the checkpoint. The same key and username produce the same ID across posts and comments. Absent or deleted usernames get a null ID. `--include-usernames` also exports the source username and Reddit account ID when available. It was enabled for the published snapshot. [Author fields](collect_threads.py#L183) · [How to use them](exports/README.md#identifiers-and-comment-coverage)

## 5. Checkpoints and retries

The working database is `<output-dir>/<subreddit>/.archive-dataset/dataset.sqlite3`. SQLite commits each page with its cursor in one transaction. One collector can write per database. Query indexes are refreshed every 25 completed threads and on exit when possible. Rerun the same command after an interruption to reuse the saved pages and exports.

The collector waits two seconds before each archive request. It retries the same page after network errors, HTTP 408, HTTP 429, HTTP 5xx, or an Arctic Shift query timeout reported as HTTP 422. Backoff starts at 15 seconds, or 60 for HTTP 429, doubles on successive failures to a 900-second base ceiling, and adds 1–5 seconds of jitter. Longer server waits take precedence. A query timeout also halves the page size down to 10 on successive retries, then resets it to the normal size after success. The retry deadline survives a restart. Other errors stop the collector. [Retry logic](archive_history.py#L110) · [HTTP handling](fetch_posts.py#L82)

With `--stats-file`, the collector updates the report after the post scan and after exports finish. Run [the stats command](docs/reproducibility.md#collection-workflow) to check progress from the saved checkpoint.
