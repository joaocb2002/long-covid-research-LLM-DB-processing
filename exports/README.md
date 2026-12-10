# r/covidlonghaulers dataset

[Study datasets v1.0](https://github.com/joaocb2002/long-covid-research-LLM-DB-processing/releases/tag/study-datasets-v1.0) provides two SQLite downloads. The screening file contains the titles and bodies of 102,510 eligible posts. The selected-thread file contains 17,140 original posts, 364,009 saved replies and the corrected classifications. The release includes the schema, example queries and file checksums.

The completed export contains **17,140 unique posts**, **364,009 comments**, and **32,401 distinct author IDs** across those posts and comments. The exported posts date from **July 24, 2020 to November 25, 2026** (UTC). Collection finished on November 27, 2026.

## File layout

Paths below are relative to `exports/covidlonghaulers/`. JSON files are UTF-8.

| Path | What it contains |
| --- | --- |
| [`threads/f4800cde80622233/`](covidlonghaulers/threads/f4800cde80622233/) | One JSON file per exported Reddit post ID. Each file contains the post, its saved comments, and flags for possible gaps. Read this folder once for whole-dataset analysis. |
| `<query>/<run>/index.json` | Query phrase, scan start and any scan notes, export settings, match count, status, and ranked thread references. Read the indexes with `status: "finished"`. The folder uses a filename-safe version of the query. |
| `.archive-dataset/dataset.sqlite3` | Local-only SQLite checkpoint containing the broader post snapshot, downloaded comments, progress, and the author-ID key. A Git clone contains the JSON and the ranks. |

### JSON fields

| Record | Fields |
| --- | --- |
| Thread | `post`, `comments`, `comments_may_be_incomplete`, `comments_notes`, `comments_error`. |
| Post | `id`, `reddit_id`, `subreddit`, `source`, `title`, `body`, `permalink`, `outbound_url`, `created_at`, `edited_at`, `archive_retrieved_at`, `score`, `upvote_ratio`, `comment_count`, `flair`, `crosspost_parent_id`, `is_self`, `locked`, `archived`, `nsfw`, `spoiler`, `stickied`, and author fields. |
| Comment | `id`, `reddit_id`, `post_id`, `parent_id`, `body`, `permalink`, `created_at`, `edited_at`, `archive_retrieved_at`, `score`, `is_submitter`, `depth`, and author fields. |
| Query result | `rank` (starts at 1 for each query), `post_id`, `file` (relative to the index folder), `comments_saved`, `comments_may_be_incomplete`. |

Timestamps are ISO 8601 in UTC when available. `created_at` is the time of posting and `archive_retrieved_at` is the retrieval time reported by the archive. An empty post body is valid. Other missing source metadata can be `null`.

### Identifiers and comment coverage

- Join query results to threads using `post_id` and `post.id`. A post can appear in several indexes, all pointing to the same thread file. An index's `matching_posts_fetched` counts all matches before a cap. The length of `results` counts exported threads for that query.
- Each comment has a bare Reddit `id`. Its `parent_id` refers to a post's `t3_…` or a comment's `t1_…` full `reddit_id`. A parent comment can be absent if the archive lacked it or it was filtered out.
- Group by non-null `author_id` to count contributions from the same Reddit account across posts and comments. The published files still include `author` (username), `reddit_author_id` (source account ID), and Reddit links where available. The generated ID is a pseudonym. The secret key is only needed to generate matching IDs for usernames in future collection using the same checkpoint.
- `post.comment_count` is the count reported by the archived post. The length of `comments` is the number actually saved. `comments_may_be_incomplete` flags a lower saved count or pagination gaps. A finished export means the collector reached the end of pagination. The archive can have gaps even when the flag is false.

## Read a query offline

Run this example with Python from the repository root. It counts the saved posts and comments in the `anxiety` group using its finished index.

```python
import json
from pathlib import Path

root = Path("exports/covidlonghaulers")
for path in sorted((root / "anxiety").glob("*/index.json")):
    index = json.loads(path.read_text(encoding="utf-8"))
    if index["status"] != "finished":
        continue
    comments = 0
    for row in index["results"]:
        thread = json.loads((path.parent / row["file"]).read_text(encoding="utf-8"))
        comments += len(thread["comments"])
    print(index["query"], len(index["results"]), comments)
```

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
