# Clinical methods and results

The [supplementary materials](Supplementary-Materials.pdf) present the methods and results together in the order used by the research companion. In the separate reading copies, [Methods](Methods.pdf) traces the sample from archive screening through message review and account-level counting. [Results](Results.pdf) compares the index patient’s symptom profile with the experiences described in the selected discussions. Each account contributes once per supported feature across its selected posts and replies.

## Sources for the figures and tables

| Location in the supplement and separate PDFs | Data and interpretation |
|---|---|
| Supplementary Figure 1 and Table 1 (Methods Figure 1 and Results Table 1A) | [Collection record](../../COLLECTION_STATS.md), [coverage](../../results/coverage.csv) and [account totals](../../results/reporting_units.csv). Of 123,510 archived records screened, 102,510 distinct posts were eligible and 17,140 matched a phrase. The 364,009 saved replies brought the review to 381,149 messages. |
| Supplementary Table 2 (Methods Table 1 and Results Table 1B) | [Search yields](tables/query_yield.csv). Percentages and the Methods bars use all 17,140 selected posts. The exclusive column counts posts matching only that phrase. |
| Supplementary Table 3 (Methods Table 2) | [Review criteria](../../analysis/protocol-v1.md). Alarm, body pain or discomfort, and increased interoceptive awareness were recorded separately. |
| Supplementary Table 4 (Results Table 2) | [Symptom pairs](tables/history_pairs.csv) and [feature counts](../../results/feature_counts.csv). Divide the count reporting both features by the count reporting the first. For example, 413 of 506 accounts reporting heightened breathing awareness also reported air hunger (81.6%). |
| Supplementary Figure 2 (Results Figure 1) | [Vector figure](figures/domain-correlates.pdf) and [pair matrix](tables/history_pairs.csv). Read down a column. Each cell gives a count and its share of accounts reporting that column’s domain. |
| Supplementary Figure 3 and Table 5 (Results Figure 2 and Table 3) | [Vector figure](figures/domain-intersections.pdf), [seven mutually exclusive regions](tables/history_regions.csv) and [overlap counts](../../results/overlap.csv). Overall percentages use all 32,401 identifiable accounts. Of these, 7,166 reported at least one domain and 25,235 had no domain documented. |
| Results section 4 | [Additional symptoms](tables/history_triple_features.csv). Among 545 accounts reporting all three domains, 494 (90.6%) reported fatigue or post-exertional malaise. |

## Reproduce the counts

Download the [study datasets](https://github.com/joaocb2002/long-covid-research-LLM-DB-processing/releases/tag/study-datasets-v1.0) or unpack the [in-repository research database](../reproducibility.md#2-recompute-from-the-included-research-database). From the repository root, run:

```bash
python3 analysis/companion/derive.py work/research.sqlite3
diff -r work/companion-tables docs/companion/tables
(cd docs/companion && sha256sum -c SHA256SUMS)
```

The [figure renderer](../../analysis/companion/figures.py) creates both Results figures and an additional chart for the website. It requires ReportLab, Times New Roman regular and bold, and Poppler. The [Results draft generator](../../analysis/companion/manuscripts.py) uses python-docx. The PDFs above are the reviewed reading copies. The [original aggregate report](../../results/results.pdf) and supplementary production tables preserve the earlier analysis.
