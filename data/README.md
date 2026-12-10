# Research database for the selected Reddit threads

[Study datasets v1.0](https://github.com/joaocb2002/long-covid-research-LLM-DB-processing/releases/tag/study-datasets-v1.0) provides two SQLite downloads. The screening file contains the titles and bodies of 102,510 eligible posts. The selected-thread file contains 17,140 original posts, 364,009 saved replies and the corrected classifications. The release includes the schema, example queries and file checksums.

[Download the compressed SQLite database](research.sqlite3.gz) or use the copy in your clone (32.6 MB compressed, 112.1 MB unpacked). The broader collector checkpoint holds 102,510 distinct retained posts. This research copy of the extraction ledger covers the 17,140 posts that matched the search and all 364,009 saved comments attached to them. It includes derived observations and links across episodes. A reader can inspect the original wording in the already-tracked thread exports.

## What's in the database?

| Table | Unit and use |
|---|---|
| `thread` | One selected post ID, its saved and archive-reported comment counts, and coverage flags. |
| `membership` | One query/thread membership, including the thread’s rank within the query. |
| `message` | One primary post or comment. `n` is its internal key, `thread` identifies the exported JSON and `pos` is zero for the post or the one-based comment position. `account` groups messages by writer where an ID was available. |
| `observation` | One corrected feature record linked by `n`, including assertion, provenance, episode and selected structured detail. Treatment detail gives name, response and an adverse-effect indicator. Modifier detail gives the reported effect. |
| `episode_link` | A supported or uncertain connection between message-local episode labels, with the original linkage strength. The aggregator applies the protocol’s continuity rules before counting co-reports. |
| `batch`, `inventory` | Batch completion status and the collection totals needed for coverage checks. |

To locate evidence, open `exports/covidlonghaulers/threads/f4800cde80622233/<thread>.json` using the message’s thread ID and position. Observation `start` and `span_length` are character offsets in the review text (nonempty title and body joined by a newline for posts, body for comments). For contextual endorsements, `context_n`, `context_start` and `context_length` point to the supporting text. Account codes are pseudonymous and can be linked back to source messages.

## Explore or reproduce

Follow the [unpacking and reproduction instructions](../docs/reproducibility.md#2-recompute-from-the-included-research-database) to generate all final CSVs. For a simple example, run this SQL in a SQLite viewer on the unpacked file. It counts distinct accounts with a supported report of heightened bodily awareness anywhere in their history (1,927).

```sql
SELECT count(DISTINCT m.account) AS accounts
FROM observation AS o
JOIN message AS m ON m.n = o.n
WHERE o.feature = 'C' AND o.assertion IN ('clear', 'interpreted');
```

The [account-history analysis](../docs/companion/README.md) intersects the sets of accounts supporting each feature. For symptoms within the same presentation use the aggregation code’s episode-link logic. Grouping by account alone can combine features reported in different episodes. Studying an uncoded symptom requires returning to the thread text.

The [database builder](../analysis/build_research_db.py) copies the reviewed research fields into a new SQLite file. The original operational ledger, correction logs and collector checkpoint stay local. The [compressed-file checksum](SHA256SUMS) identifies this database version and the [full-table checksums](full-tables.sha256) identify the original computed output.
