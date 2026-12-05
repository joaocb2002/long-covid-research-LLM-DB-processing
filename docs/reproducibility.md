# Reproducing the results

Run commands from the repository root in a POSIX shell. Opening the [CSV tables](../results/) or [Results manuscript](companion/Results.pdf) requires no setup. Source collection and model calls are unnecessary for either reproduction level below.

## 1. Check and display public aggregates

Verify the reviewed files on Linux with `(cd results && sha256sum -c SHA256SUMS)`. On macOS use `shasum -a 256 -c SHA256SUMS` inside the same directory. To reproduce the companion’s cumulative account-history totals using only the public table and Python’s standard library:

```sh
python3 - <<'PY'
import csv
with open("results/overlap.csv", newline="") as stream:
    exact = {int(r["core_count"]): int(r["account_ever_accounts"])
             for r in csv.DictReader(stream) if r["support"] == "inclusive"}
for threshold in (1, 2, 3):
    print(threshold, sum(n for k, n in exact.items() if k >= threshold))
PY
```

For offline collection tests and optional report rendering, create a Python 3.10+ environment. Package installation may require network access.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r analysis/requirements-report.txt
.venv/bin/python -m unittest discover -v
.venv/bin/python analysis/report.py --public
```

The public command reads reviewed CSVs and snapshot metadata and writes `work/clinician-report.pdf`. The matching original episode-based report is `results/results.pdf`. The original production PDF is preserved locally in `analysis/results/`.

The collector declares beautifulsoup4 4.15.0 and requests 2.33.0. Repository validation used Python 3.12.13, SQLite 3.53.3 and ReportLab 4.4.9 for the offline tests, research database replay and report comparison. The report dependency file records the tested renderer. The production record identifies the model and reasoning settings but provides no complete historical Python environment lock.

## 2. Recompute from the included research database

The [compressed SQLite file](../data/research.sqlite3.gz) contains the corrected observations and the collection inventory. From the repository root, verify and unpack it, then use the same aggregation code as the original run. Python 3.10+ and gzip are sufficient.

```sh
(cd data && sha256sum -c SHA256SUMS)
mkdir -p work
gzip -dc data/research.sqlite3.gz > work/research.sqlite3
python3 analysis/aggregate.py --research-db work/research.sqlite3
(cd work/recomputed && sha256sum -c ../../data/full-tables.sha256)
```

The last command checks every regenerated CSV against the complete original tables. The report uses the smaller curated selection under `results/`. The [database guide](../data/README.md) includes an example query and explains how to follow a finding to the source discussion.

With the original restricted batch artifacts, maintainers can additionally run `python3 analysis/ops.py audit` to verify accepted file hashes and source visibility.

A single maintainer command refreshes the publication view from the authoritative final files. It checks the complete candidate output against the reviewed checksum list before replacing any publication file.

```sh
.venv/bin/python analysis/export_results.py
```

Semantic extraction is a separate operation requiring the source snapshot, prompts, model/tool access and source checks. Repeating it can produce different annotations. The research copy already incorporates the final corrections. Interim output under `analysis/results/partial/` is outside the publication workflow.

For the additional account-history pair matrix, three-domain subgroup and manuscript figures, see the [companion source and replay guide](companion/README.md).

## Collection workflow

The [collection protocol](../PIPELINE.md) and [query file](../backfill_queries.txt) specify the original settings. To inspect an existing collector checkpoint, run `.venv/bin/python dataset_stats.py r/covidlonghaulers --output-dir exports` locally. The public JSON indexes support the [offline inspection example](../exports/README.md#read-a-query-offline).

For a separate collection run, this historical command uses the archive available at run time and writes into ignored working storage. Archive changes can yield different posts and comments.

```sh
.venv/bin/python -u collect_threads.py r/covidlonghaulers --archive --comprehensive \
  --queries-file backfill_queries.txt --include-usernames \
  --output-dir work --stats-file work/COLLECTION_STATS.md
```

The same output directory and settings allow resumption after interruption. See the [checkpoint and retry rules](../PIPELINE.md#5-checkpoints-and-retries).
