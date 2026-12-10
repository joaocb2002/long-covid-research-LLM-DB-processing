# Data availability and attribution

[Study datasets v1.0](https://github.com/joaocb2002/long-covid-research-LLM-DB-processing/releases/tag/study-datasets-v1.0) provides two SQLite downloads. The screening file contains the titles and bodies of 102,510 eligible posts. The selected-thread file contains 17,140 original posts, 364,009 saved replies and the corrected classifications. The release includes the schema, example queries and file checksums.

The November 2026 dataset entered Git in commit `8b6ddfe3f2c98b40e52c1732d9916a3b5b06123c`. Its 17,140 canonical JSON threads and 11 finished query indexes are already tracked. Each thread may include third-party health narratives, usernames, source identifiers and Reddit links. Generated author IDs are pseudonyms. The existing [Unlicense](../LICENSE) covers original project code and documentation. Rights to Reddit posts and comments remain with their respective rights holders. Collection used Arctic Shift. When referring to the data, identify the subreddit, November 2026 snapshot and collection commit. [Snapshot identifiers](../results/snapshot.json)

The repository maintainer has chosen to continue sharing the tracked source snapshot alongside the aggregate findings. Readers with repository access can inspect the archived posts and comments, including usernames where available.

## Research database and collector checkpoint

The [SQLite research database](../data/README.md) derives from the corrected extraction ledger (DB1). Its post population is the phrase-selected subset of the broader collector checkpoint (DB2). For each selected post it also includes saved comment metadata, account groupings and the features extracted from that discussion. The source text is available through the thread exports. The research database adds annotations and episode links that the collector never held.

## Patient-provided case references

The patient selected the [clinical history and treatment course](../case-report/clinical-history-and-treatment-course.pdf), [additional case material](../case-report/additional-case-material.pdf) and [symptom pattern and analysis questions](../case-report/symptom-pattern-and-analysis-questions.md) for inclusion in the repository. The PDFs reproduce the source files used during analysis. The Markdown document edits the original working notes for readability and distinguishes patient descriptions from the proposed clinical explanation.

## Files selected for the results view

The [current companion tables](companion/README.md) add account-history pair counts and additional symptoms among accounts reporting all three domains. Their inputs are the same corrected observations used for the original production tables.

The original computation writes to local `analysis/results/`. The reviewed view in [results](../results/) includes coverage, reporting units, coherent and account-ever overlap, core combinations, the symptom co-reporting matrix and the clinician PDF rendered from the primary analysis. The matrix uses fixed feature codes. Some aggregate cells have small counts. They contain no account, message, quotation or narrative fields.

The feature table retains inclusive, all-account, either-provenance rows. Associated pairs and triples are limited to those displayed in the report. Three-core extensions cover the associated symptoms discussed in the report and README. Treatment rows are restricted to the report’s named interventions, pooled across overlap groups. The complete treatment-name field can contain free text. The compact CSV selection omits the long tail. The research database retains treatment labels and coded responses for full aggregation. Response counts can overlap across courses.

Detailed overlap compositions with tied patterns, combinations of multiple extensions, modifier-effect strata and other full stratified tables can be regenerated from the research database. The reviewed outputs support interpretation without exposing the more granular cross-tabulations. The [refresh operation](../analysis/export_results.py) checks the selected files against the frozen publication manifest.

## Restricted working files

- The collector checkpoint under `exports/covidlonghaulers/.archive-dataset/` holds the broader retained-post frame, downloaded comments, resume state and secret author-ID key.
- The extraction ledger under `analysis/state/` holds message/account mappings, evidence spans, episodes and correction history. Batch outputs, source-level manifests, worker logs and the correction script containing exact source excerpts stay local.
- The original production task with private paths, editable clinical documents and unpublished manuscript drafts remain local. Repository results describe the Reddit analysis. Case-report authorship and clinical endorsement are separate decisions.
