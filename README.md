# Long COVID symptom reports in r/covidlonghaulers

This descriptive companion to an individual Long COVID case report asks how often Reddit accounts described persistent bodily alarm, diffuse discomfort and unusually prominent internal sensations together. The clinical case report is the primary work. The figures here describe a November 2026 archive snapshot.

## From archive records to reviewed messages

We scanned 123,510 archive records and retained 102,510 distinct posts after filtering and deduplication. The 21,000-record difference includes repeated IDs and skipped records, such as removed posts or posts lacking a title. The original scan did not record how many fell into each category. [Collection record](COLLECTION_STATS.md)

We selected **all 17,140 posts whose title or body matched at least one of the 11 search phrases**, or **16.7% of the 102,510 retained posts**. This percentage describes what the search selected. Other posts could describe similar experiences in different words. In each selected thread, the analysis also reviewed every saved comment, including replies that used none of the phrases. [Search phrases](backfill_queries.txt) · [Matching rules](PIPELINE.md)

| Collection step | Count | What was counted |
|---|---:|---|
| Archive post records scanned | 123,510 | Records encountered during the subreddit scan |
| Distinct subreddit posts retained | 102,510 | Unique posts in the collected archive frame after filtering |
| Posts selected by 11 title/body phrases | 17,140 | Unique threads across 21,010 overlapping query memberships |
| Associated comments saved | 364,009 | All saved comments in those threads, including replies without a search phrase |
| Posts and comments reviewed | 381,149 | All primary messages across 2,681 accepted batches |
| Distinct accounts in the selected corpus | 32,401 | Non-null account IDs across posts and comments |

Extraction recorded at least one observation in **178,705 messages**. **23,340 accounts** had an observation of any coded type, including associated symptoms, uncertain descriptions and explicit denials. Messages without an account ID contribute to message and observation totals. Account counts exclude them. [Coverage](results/coverage.csv) · [Reporting units](results/reporting_units.csv)

## Which features did accounts describe?

| Domain | Meaning in this analysis | Accounts with the feature |
|---|---|---:|
| A · Persistent bodily alarm | Sustained or repeatedly sustained bodily alarm, feeling physically on edge or involuntary hypervigilance | 3,677 |
| B · Diffuse bodily discomfort | Widespread discomfort, tension or pain, including difficulty feeling physically comfortable | 4,256 |
| C · Heightened internal bodily awareness | Unusually prominent or intrusive awareness of bodily processes such as breathing, heartbeat or digestion | 1,927 |

The primary analysis included clear reports, reasonable interpretations of informal or incomplete wording, and replies endorsing another writer’s description within an identifiable scope. A mention of anxiety alone could not establish bodily alarm. Fatigue, post-exertional malaise (PEM), cognitive complaints, sleep disturbance and conscious worry could all be present alongside the core features. [Extraction protocol](analysis/protocol-v1.md)

### How often did the features occur together?

Each account contributed its largest supported set of core features in a coherent personal presentation. Statements across messages could be joined when the writer’s narrative supported continuity.

| Highest overlap within a presentation | Accounts with exactly this many | Accounts with at least this many |
|---|---:|---:|
| One domain | 5,993 | 7,166 |
| Two domains | 1,027 | 1,173 |
| Three domains | **146** | **146** |

The last column is cumulative. Across all coherent presentations, **793 accounts** described A with B, **358** described A with C and **393** described B with C. These pairs can overlap and include accounts with all three. Counting features anywhere in an account’s history gives **545** with A, B and C, even if they appeared in different presentations. [Overlap distribution](results/overlap.csv) · [Core combinations](results/core_combinations.csv)

### What else did writers report?

| Selected associated feature | Accounts reporting it anywhere | Accounts reporting it in a presentation with all three core features |
|---|---:|---:|
| Fatigue | 9,031 | 77 |
| Cognitive complaints | 8,346 | 72 |
| Sleep disturbance | 6,620 | 92 |
| PEM | 4,186 | 53 |

The first column of counts covers the selected corpus. The last covers co-reporting within the **146** accounts with a coherent three-domain presentation. For example, fatigue and cognitive complaints occurred together in **4,615 accounts** across the selected corpus. [Feature counts](results/feature_counts.csv) · [Three-domain extensions](results/three_core_extensions.csv) · [Associated combinations](results/associated_combinations.csv)

**Synthetic counting example.** A post matching two phrases appears in two query indexes and enters review once. If its writer describes bodily alarm there and repeats that description in a reply, both messages can carry observations. The writer still counts once for A.

## Reading the evidence

Native model workers read disjoint assignments with local discussion context. Structural validation checked coverage, identifiers, codes and evidence spans. Source-visibility checks verified that assigned text appeared in worker outputs. A bounded review checked selected findings against their sources and recorded corrections. Clinical precision and recall were never measured. [Methods and limitations](docs/analysis-methods.md)

Accounts are proxies for writers. Selection by post wording, archive gaps, missing replies and self-report limit generalization. Silence leaves a feature unknown. Presentations vary, and the domains overlap conceptually. Difficulty expressing internal feelings may affect ascertainment in an unmeasured direction. These counts describe written overlap. They cannot establish prevalence, severity, a diagnosis, insular dysfunction or treatment efficacy.

## Reading and reproducing the results

- For the individual case, see the [clinical history and treatment course](case-report/clinical-history-and-treatment-course.pdf), [additional case material](case-report/additional-case-material.pdf) and [patient’s symptom pattern and analysis questions](case-report/symptom-pattern-and-analysis-questions.md).
- For the Reddit findings, read the [clinician report](results/results.pdf) or open the [aggregate tables and data dictionary](docs/data-dictionary.md).
- To reproduce the counts or explore another combination of coded features, download the [SQLite research database](data/research.sqlite3.gz). It covers the query-selected threads and their saved comments, with account groupings, symptom observations and links between reported episodes. The [database guide](data/README.md) explains the schema and how to query it.
- Inspect [collection methods](PIPELINE.md), the [collection record](COLLECTION_STATS.md), the [selected export layout](exports/README.md) and the [analysis code and protocols](analysis/README.md).
- From the repository root, run `(cd results && sha256sum -c SHA256SUMS)` to check the publication files. To rebuild the report from public totals, run `python3 -m pip install -r analysis/requirements-report.txt` in an activated Python 3.10+ environment, then run `python3 analysis/report.py --public`. The [reproduction guide](docs/reproducibility.md) covers setup, tests and recomputing the tables from the research database.
- See [data availability and attribution](docs/data-availability.md) for the tracked source snapshot, the scope of the [code license](LICENSE) and version identifiers. The [roadmap](docs/ROADMAP.md) records the remaining work.
