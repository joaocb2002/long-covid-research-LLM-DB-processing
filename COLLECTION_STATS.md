# Collection statistics for r/covidlonghaulers

This report records the November 2026 run using [the final query list](backfill_queries.txt). The archive scan started on **November 25, 2026 at 19:44:32 UTC**. The [collection protocol](PIPELINE.md) defines the filters, matching, pagination, and checkpoints.

To print counts from the original local checkpoint, run this from the repository root.

```bash
.venv/bin/python dataset_stats.py r/covidlonghaulers --output-dir exports
```

For a new run, use its own output directory and query list. The [export guide](exports/README.md) lists the counts available from the GitHub JSON files alone.

## Archive estimate

Arctic Shift's monthly counts summed to **123,528 posts** on **November 26, 2026 UTC**. The series runs from July 2020 through partial November 2026. [Source data](https://arctic-shift.photon-reddit.com/api/time_series?key=r%2Fcovidlonghaulers%2Fposts%2Fcount&precision=month)

| Year | Archived posts |
|---|---:|
| 2020 | 3,129 |
| 2021 | 16,321 |
| 2022 | 27,984 |
| 2023 | 24,608 |
| 2024 | 23,492 |
| 2025 | 17,568 |
| 2026, partial | 10,426 |
| **Total** | **123,528** |

<!-- dataset-stats:start -->

## Current collection counts

Updated 2026-11-27 21:00 UTC. The r/covidlonghaulers post scan is **complete**.

| Measure | Count |
|---|---:|
| Archive records scanned | 123,510 |
| Post batches retrieved | 1,349 |
| Distinct posts saved | 102,510 |
| Saved posts with body text | 92,947 |
| Saved posts without body text | 9,563 |
| Distinct matching posts | 17,140 |
| Sum of query matches | 21,010 |
| Posts matching exactly one query | 13,922 |
| Posts matching multiple queries | 3,218 |
| Comment batches retrieved | 19,272 |
| Comment records scanned | 372,425 |
| Comments saved | 364,009 |
| Posts with completed comment retrieval | 17,140 |

Saved post dates run from 2020-07-24 to 2026-11-25 (UTC).

## Matches by query

| Query | Matches | Only this query | Selected for export | Threads exported |
|---|---:|---:|---:|---:|
| anxiety | 9,005 | 6,602 | 9,005 | 9,005 |
| headaches | 3,837 | 2,442 | 3,837 | 3,837 |
| palpitations | 2,817 | 1,562 | 2,817 | 2,817 |
| dysautonomia | 2,362 | 1,638 | 2,362 | 2,362 |
| head pressure | 1,534 | 888 | 1,534 | 1,534 |
| fight or flight | 617 | 269 | 617 | 617 |
| wired | 284 | 153 | 284 | 284 |
| body pain | 250 | 164 | 250 | 250 |
| alarm | 151 | 108 | 151 | 151 |
| dyspnea | 135 | 92 | 135 | 135 |
| hypervigilance | 18 | 4 | 18 | 18 |

There are **21,010 selections across queries**. A post counts once in each query it matches. “Only this query” counts posts that match no other phrase in the final list. “Threads exported” counts distinct post IDs with a saved file for that query. Several queries can link to one shared thread file.

<!-- dataset-stats:end -->

## Collection notes

- The post scan finished on November 26, 2026. “Archive records scanned” counts rows after dropping duplicates carried over from page boundaries. The **21,000-record difference** between scanned and retained records combines skipped records and repeated IDs. Per-rule counts are unavailable for this scan. A post counts as having body text if any text remains after trimming whitespace. Batch totals count successfully processed pages.
- At **58,065 records scanned**, with the oldest saved post dated **September 8, 2023**, `fight-or-flight` matched **389** posts. The completed scan added **228** matches, giving **617**. The cleaned query `fight or flight` matches those same posts. The removed typo `headcahes` matched **0** posts.
- The old `fight-or-flight` export stopped at **570 of 617** threads. The canonical `fight or flight` export can reuse those completed threads. The live table counts entries by exact query label.
- On November 26, 2026, **716 existing thread exports** were moved into **708 shared JSON files**. Their content and per-query ranks were verified. The conversion removed **8 duplicate thread bodies**.
- The previous 5,000-per-query cap affected `anxiety`, which had **9,005** matches. Under that rule, the cleaned list had **17,005 selections across queries**. The uncapped run selects all **21,010** query matches, including matches shared across terms.
- A local benchmark of filtering and standardizing 100 synthetic archive records took a median of **0.42 milliseconds per batch**. Each batch contained 83 accepted and 17 skipped records. This timing covers the Python filtering step.
