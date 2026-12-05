# How often do people in a Long COVID community describe symptoms like those in this case?

The case report describes a patient who felt persistently on alert after COVID, even without conscious worry. Ordinary sensations became hard to ignore. A heartbeat could pound despite a normal rate, and breathing and digestion drew attention involuntarily. The patient also described widespread physical tension and pain, scalp burning and an exaggerated startle response. The clinical draft proposes that changes in how the brain processes bodily signals, potentially involving the insula, could help explain this presentation. [Clinical history](case-report/clinical-history-and-treatment-course.pdf) · [Patient’s symptom descriptions and research questions](case-report/symptom-pattern-and-analysis-questions.md)

This companion study asks **which parts of that experience recur in other people’s accounts, how often, and in what combinations**. Across **381,149 posts and comments** in r/covidlonghaulers, **1,173 distinct accounts** described at least two broad aspects of the presentation together. More specific parallels also emerged. For example, **148 accounts** described a pounding heartbeat and reported a normal or non-elevated heart rate during symptoms within the same presentation. These recurring descriptions give clinicians specific experiences to ask about when assessing similar patients. [Core overlap](results/overlap.csv) · [Symptom co-reporting matrix](results/coreporting_matrix.csv)

## Why these discussions were selected

The case hypothesis guided the choice of 11 search phrases. They cover terms a writer might use for a bodily state (*wired*, *fight or flight*), a sensation (*palpitations*, *head pressure*), or an interpretation of the experience (*anxiety*, *dysautonomia*). Someone who feels persistently on alert may call it anxiety. Someone else may use the same word for conscious worry. We included both discussions at collection and used the writer’s description and reply context to determine which features, if any, the text supported. [Full phrase list](backfill_queries.txt) · [Extraction rules](analysis/protocol-v1.md)

**Anxiety was the most frequent of the 11 search phrases.** It matched the title or body of **9,005 of 17,140 selected posts (52.5%)**. A post could match several phrases. This percentage measures the reach of a search term. Establishing bodily alarm required evidence in the account beyond the word *anxiety*. [Counts by search phrase](COLLECTION_STATS.md)

| From the November 2026 archive to the analysis | Count |
|---|---:|
| Archive post records scanned | 123,510 |
| Distinct subreddit posts retained after filtering and deduplication | 102,510 |
| Distinct posts matching at least one phrase, each opening one selected thread | 17,140 (16.7% of 102,510 retained posts) |
| Saved comments in those threads, including replies with no search phrase | 364,009 |
| Posts and comments reviewed across 2,681 accepted batches | 381,149 |
| Distinct non-null Reddit account IDs across those messages | 32,401 |

Every matching post in the retained archive entered the analysis. The difference between scanned records and retained posts includes repeated IDs and skipped records, with no count by reason. Other posts could describe similar experiences in different words. The 21,010 memberships across search phrases resolve to the 17,140 unique threads above. [Collection methods](PIPELINE.md) · [Coverage](results/coverage.csv)

## Which aspects of the patient’s experience recurred?

Each row below follows a particular clinical question. Counts refer to distinct accounts in the selected discussions. The last column requires evidence for both features in a coherent personal presentation. An account can appear in several rows.

| Question suggested by the case | Accounts reporting the first feature | Accounts also reporting the second feature in that presentation |
|---|---:|---:|
| Did writers describe a pounding heartbeat even when the reported rate was normal or non-elevated? | Pounding heartbeat · 1,462 | Normal or non-elevated rate during symptoms · 148 |
| Did difficulty getting enough air accompany unusually noticeable breathing? | Air hunger · 4,717 | Heightened awareness of breathing · 314 |
| Did writers distinguish sustained bodily alarm from conscious worry? | Persistent bodily alarm · 3,677 | Alarm described as occurring without worry · 929 |
| Did writers who described diffuse discomfort also describe heightened sensitivity to touch? | Diffuse discomfort · 4,256 | Discomfort with touch · 155 |

Other case-relevant features included burning sensations in the head (596 accounts) and exaggerated startle (289). The differences in frequency help identify which questions might be informative in clinical follow-up. A writer’s silence about a feature leaves its status unknown. [Feature counts](results/feature_counts.csv) · [Pair counts](results/coreporting_matrix.csv)

### How much of the broader pattern appeared together?

To compare accounts written in different words, the analysis grouped descriptions into three domains. **A** covers persistent bodily alarm or involuntary hypervigilance (3,677 accounts), **B** covers diffuse discomfort, tension or pain (4,256), and **C** covers unusually prominent or intrusive internal bodily sensations (1,927). These domains summarize part of the patient’s profile. They can overlap conceptually, and they carry no diagnostic or severity threshold. [Definitions](analysis/protocol-v1.md) · [Core combinations](results/core_combinations.csv)

| Largest number of domains supported within one presentation | Accounts with exactly this many | Accounts with at least this many |
|---|---:|---:|
| One | 5,993 | 7,166 |
| Two | 1,027 | 1,173 |
| Three | 146 | 146 |

The cumulative totals correspond to **22.1%** of the 32,401 identifiable accounts in the selected corpus for at least one domain and **3.6%** for at least two. The two-domain combinations were bodily alarm with diffuse discomfort (793 accounts), alarm with intrusive bodily sensations (358), and discomfort with intrusive bodily sensations (393). These pair counts overlap and include accounts reporting all three. Across an account’s entire history, 545 accounts mentioned all three domains. Requiring narrative evidence connecting them within one presentation yielded 146. [Overlap distribution](results/overlap.csv) · [Core combinations](results/core_combinations.csv)

Overlap also left room for clinically important differences. The patient described preserved exercise capacity and an absence of fatigue and post-exertional malaise (PEM). Of the 146 accounts with all three domains together, 77 reported fatigue within that presentation, 53 reported PEM, 72 reported cognitive complaints and 92 reported sleep disturbance. These features could coexist. The analysis required no particular fatigue, sleep, cognitive or worry profile. [Three-domain presentations](results/three_core_extensions.csv)

## What the evidence supports

A large language model read each saved message using a common protocol. Direct personal descriptions and contextual endorsements were eligible, including informal wording whose meaning was reasonably clear. Across the corpus, 178,705 messages contained observations, and 23,340 accounts had at least one coded observation of any type, including uncertainty or denial. Repeating a symptom in several replies still counted once per account. Statements across messages could support a combination when the narrative linked them. [Methods](docs/analysis-methods.md) · [Reporting units](results/reporting_units.csv)

The repeated pairings show that specific elements of the case recur together in other writers’ descriptions. This warrants clinical investigation of how those sensations relate within individual patients. Several explanations could fit the same words. Testing the proposed insular mechanism would require independent clinical and physiological evidence.

The sample comes from one self-selected community and from threads chosen for case-relevant language. An account is a proxy for a writer, diagnoses were unverified, and some comments or their context were missing. Structural checks verified coverage, attribution and evidence spans. Selected passages were checked and corrections recorded, but clinical precision and recall were never measured. The data support descriptive counts in this collection. The prevalence of this presentation among people with Long COVID remains unknown. [Methods and limitations](docs/analysis-methods.md)

## Reading and reproducing the results

- Read the [Methods](docs/companion/Methods.pdf) and [Results](docs/companion/Results.pdf) prepared for clinical review. The [companion source guide](docs/companion/README.md) links each figure and table to its underlying data.
- Explore the corpus selection, symptom pairs and account intersections in the [local research page](website/README.md#local-preview).
- For the individual case, see the [clinical history and treatment course](case-report/clinical-history-and-treatment-course.pdf), [additional case material](case-report/additional-case-material.pdf) and [patient’s symptom pattern and analysis questions](case-report/symptom-pattern-and-analysis-questions.md).
- For the original research question and proposed approach, read the [two-page analysis plan](docs/long-covid-reddit-analysis-plan.pdf). The [completed methods](docs/analysis-methods.md) explain how the team put the plan into practice.
- For the Reddit findings, read the [clinician report](results/results.pdf) or open the [aggregate tables and data dictionary](docs/data-dictionary.md).
- To reproduce the counts or explore another combination of coded features, download the [SQLite research database](data/research.sqlite3.gz). It covers the query-selected threads and their saved comments, with account groupings, symptom observations and links between reported episodes. The [database guide](data/README.md) explains the schema and how to query it.
- Inspect [collection methods](PIPELINE.md), the [collection record](COLLECTION_STATS.md), the [selected export layout](exports/README.md) and the [analysis code and protocols](analysis/README.md).
- From the repository root, run `(cd results && sha256sum -c SHA256SUMS)` to check the publication files. To rebuild the report from public totals, run `python3 -m pip install -r analysis/requirements-report.txt` in an activated Python 3.10+ environment, then run `python3 analysis/report.py --public`. The [reproduction guide](docs/reproducibility.md) covers setup, tests and recomputing the tables from the research database.
- See [data availability and attribution](docs/data-availability.md) for the tracked source snapshot, the scope of the [code license](LICENSE) and version identifiers. The [roadmap](docs/ROADMAP.md) records the remaining work.
