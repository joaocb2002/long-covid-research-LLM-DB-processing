# How the dataset is built

The full-history run reads Reddit posts from Arctic Shift and stores them in a local SQLite database. See the [README](README.md) for commands and [COLLECTION_STATS.md](COLLECTION_STATS.md) for counts.

## 1. Scan and save posts

The collector works backward through the subreddit archive, in batches of up to 100 records. It validates the page and removes repeated IDs from the overlap with the previous page before counting scanned records. A malformed page raises an error.

The collector skips a post when its removal category is set, its body is exactly `[removed]` or `[deleted]`, its title or ID is empty, or its subreddit differs from the requested one. A malformed Reddit ID on a remaining record raises an error. An empty body is allowed. SQLite keeps one record per Reddit post ID. [Validation](archive_history.py#L24) · [Filtering](fetch_posts.py#L234) · [Saving](collect_threads.py#L128)

Each saved post has a title, optional body, author username and IDs when available, posting date, Reddit link, and available metadata such as score, flair, and reported comment count.

## 2. Match your queries

After the scan finishes, local Python checks the title and body for each phrase in the run's query list. It matches consecutive whole words and ignores case and punctuation. `fight or flight` and `fight-or-flight` give identical results. Title matches rank first, followed by body matches and then newer posts. The full-history run selects every match by default.

## 3. Fetch comments and export threads

The collector uses Arctic Shift’s comment search, which accepts one post ID per request. The first page requests up to 25 comments if the post reports fewer than 25, up to 50 if it reports 25–49, and up to 100 otherwise. If that page fills up, the collector asks for up to 100 comments per subsequent page and continues to the end. It also checks posts that report zero comments. [Arctic Shift API](https://github.com/ArthurHeitmann/arctic_shift/blob/master/api/README.md#posts-and-comments)

It skips comments with an invalid ID, an empty or missing text body, or a body equal to `[removed]` or `[deleted]`. It keeps the parent ID for each reply. SQLite stores each post and its downloaded comments once. Later queries reuse those comments by post ID.

Each query gets a ranked `index.json` under `exports/<subreddit>/<search-term>/<run>/`. Its `file` entries point to shared JSON files under `exports/<subreddit>/threads/`. The thread file contains the post, its saved comments, and any coverage flags. Several queries can point to the same file. The index keeps each query's rank. Resolve each `file` path relative to the folder containing its index.

## 4. Resume and measure progress

The collector saves each page and its checkpoint together in `exports/<subreddit>/.archive-dataset/dataset.sqlite3`. It spaces requests by at least two seconds. After an isolated query timeout, it reduces the page size and waits 16–20 seconds before the normal pause. Repeated failures and explicit `Retry-After` instructions can extend the wait. On HTTP 429, it also follows the server's rate-limit reset headers.

Keep the query list and output directory for the run. Press **Ctrl+C** in the collector terminal to stop, and rerun the same command to continue from the database checkpoint.

[COLLECTION_STATS.md](COLLECTION_STATS.md) records the scanned, saved, matched, and exported counts. Update this guide when a collection rule or workflow step changes.
