# Clinical research companion

| Document | Reading copy |
|---|---|
| Methods · archive selection, search yields, extraction, counting and reproducibility | [PDF](Methods.pdf) |
| Results · symptom-level patterns, message sources and overlap across presentations | [PDF](Results.pdf) |

The two manuscripts describe the November 2026 corpus and December 2026 extraction. They use the patient’s case as a clinical anchor and report distinct identifiable accounts in the selected discussions. The [research page](../../website/README.md) provides the same figures, accessible tables and an interactive pair comparison.

## Sources for each analysis

| Result | Data and counting rule |
|---|---|
| Methods Table 1 | [Query yields](tables/query_yield.csv). Group the research database’s query memberships by thread before counting a phrase’s exclusive matches. |
| Results Table 1 | [Coverage](../../results/coverage.csv) and [reporting units](../../results/reporting_units.csv). Post selection, message review and account attribution use separate denominators. |
| Results Figure 1 | [Message-source table](tables/feature_source.csv) and [vector figure](figures/report-source.pdf). Each account with inclusive support for a feature falls into one source category across its selected history. A “reply only” account could have written an opening post about a different subject. |
| Results Table 2 and Figure 2 | [Feature counts](../../results/feature_counts.csv), [co-reporting matrix](../../results/coreporting_matrix.csv) and [vector figure](figures/domain-correlates.pdf). Divide the distinct-account pair count within a coherent presentation by the marginal count of the stated anchor. |
| Results Figure 3 | [Seven history regions](tables/history_regions.csv), [domain marginals and intersections](../../results/core_combinations.csv) and [vector figure](figures/domain-intersections.pdf). Each account belongs to its exact set across the selected history. |
| Results Table 3 and evidence for the three-domain group | [Highest coherent overlap](../../results/overlap.csv) and [evidence scope](tables/triple_evidence.csv). Sum exact categories at or above each threshold. A single-message triple requires a shared non-null local episode. |
| Clinical variation | [Additional features in three-domain presentations](tables/triple_companions.csv). Either fatigue or PEM counts a writer once if present in a qualifying presentation. Both together requires both in the same qualifying presentation. |

These secondary summaries reuse the frozen inclusive assertions and episode links. The original extraction and aggregate tables remain the reference for the primary analysis.

## Reproduce the additional tables

From the repository root, unpack the [verified research database](../reproducibility.md#2-recompute-from-the-included-research-database) and run the following commands. The database is opened read-only. The first command writes five CSVs to ignored working storage.

```bash
python3 analysis/companion/derive.py work/research.sqlite3
diff -r work/companion-tables docs/companion/tables
(cd docs/companion && sha256sum -c SHA256SUMS)
```

[Figure source](../../analysis/companion/figures.py) uses ReportLab, Times New Roman regular and bold, and Poppler’s `pdftoppm` to produce vector PDFs and 360 dpi images. [Manuscript source](../../analysis/companion/manuscripts.py) uses python-docx to generate editable Word files locally. Git ignores those drafts. These authoring commands overwrite the generated documents and figures. Integrate any clinician edits into the manuscript source before regenerating. Re-export matching reading PDFs from the approved Word files with Times New Roman installed. Review the rendered pages and refresh the companion checksums after changing the deliverables.
