# r/covidlonghaulers dataset

The completed export contains **17,140 unique posts**, **364,009 comments**, and **32,401 distinct author IDs** across those posts and comments. The exported posts date from **July 24, 2020 to November 25, 2026** (UTC). Collection finished on November 27, 2026.

## Where to find things

All dataset paths below are inside `exports/covidlonghaulers/`.

| Path | What it contains |
| --- | --- |
| [`threads/f4800cde80622233/`](covidlonghaulers/threads/f4800cde80622233/) | One JSON file per exported Reddit post ID. Each file contains the post, its saved comments, and flags for possible gaps. Read this folder once for whole-dataset analysis. |
| `<query>/<run>/index.json` | The ranked results for one query. Each result has a `post_id`, a `rank`, and a `file` path relative to the index folder. Use the index with `status` set to `finished`. |
| `.archive-dataset/dataset.sqlite3` | The working database on the collection machine. It holds the retained subreddit posts, downloaded comments, checkpoints, and the local author key. Keep it to reuse completed downloads. A Git clone contains the finalized JSON export and indexes. |

A post that matches several queries appears in each relevant index. Every index points to the same thread file, so the text and comments are saved once in the shared folder. SQLite keys posts by Reddit post ID and comments by post ID and comment ID. Each comment's `parent_id` connects it to the post or comment it replies to.

Both posts and comments carry `author_id`. The same username produces the same ID within this dataset, so you can group posts and comments by Reddit account. Unavailable authors have `null` IDs. This export also includes `author` (username) and `reddit_author_id` where available.

The `fight-or-flight/` folder's finished index has the query label `fight or flight` and 617 entries. The collection machine also retains an earlier partial index for that term.

## Collection snapshot

| Measure | Count |
| --- | ---: |
| Archive post records scanned | 123,510 |
| Distinct subreddit posts retained in SQLite | 102,510 |
| Distinct posts exported | 17,140 |
| Exported posts with nonblank body text | 17,001 |
| Ranked entries across all query indexes | 21,010 |
| Posts matching one query / multiple queries | 13,922 / 3,218 |
| Comments saved | 364,009 |
| Threads with no saved comments | 565 |
| Threads flagged for possible comment gaps | 964 |
| Distinct author IDs on posts | 7,684 |
| Distinct author IDs on comments | 31,690 |
| Distinct author IDs on both posts and comments | 6,973 |
| **Distinct non-null author IDs across posts and comments** | **32,401** |

Comment collection finished for every selected post. The `comments_may_be_incomplete` flag marks possible gaps, such as when the number of saved comments falls below the post's reported count.

## Query counts

| Query | Posts | Only this query |
| --- | ---: | ---: |
| anxiety | 9,005 | 6,602 |
| headaches | 3,837 | 2,442 |
| palpitations | 2,817 | 1,562 |
| dysautonomia | 2,362 | 1,638 |
| head pressure | 1,534 | 888 |
| fight or flight | 617 | 269 |
| wired | 284 | 153 |
| body pain | 250 | 164 |
| alarm | 151 | 108 |
| dyspnea | 135 | 92 |
| hypervigilance | 18 | 4 |

See the [pipeline guide](../PIPELINE.md) for matching and filtering rules and the [collection log and counts](../COLLECTION_STATS.md) for the scan and collection history.
