# Completed corpus analysis

Stage 2 established the clinical question and counting plan. Stage 3 applied the [frozen protocol](protocol-v1.md) and [treatment clarification](protocol-v1.1-clarification.md) to the selected November 2026 archive. Stage 4 Part A presents those completed results. The production specification contains private clinical reference paths and stays local.

The run finished December 4, 2026 UTC. See the [original aggregate report](../results/results.pdf), [coverage table](../results/coverage.csv), [methods](../docs/analysis-methods.md) and [reproduction commands](../docs/reproducibility.md). The [current companion](../docs/companion/README.md) presents the account-history analysis derived from this snapshot. The following operational notes describe the historical worker workflow.

## Historical checkpoint and resumption procedure

From the repository root:

```sh
python3 analysis/ops.py status
```

1. Check the deadline in `analysis/state/run.json` and inspect the native worker list for recorded active assignments. Match each live worker to the same batch before filling vacancies. A stalled observation can be checked again against the original worker handle.
2. Run `python3 analysis/ops.py ingest --batch BATCH_ID` for each completed result awaiting validation. It checks the exact source rows shown to the worker, validates the schema and evidence against the ledger, commits records and coverage in one transaction, and records available worker usage. Import after the worker finishes or confirms that the atomic file is final.
3. For each vacancy, launch a native Codex worker on one pending batch. Use the specified GPT-6.2-Sol model, medium reasoning and Standard service settings. Give it the protocol, the [treatment-use clarification](protocol-v1.1-clarification.md) for batch 15 onward and its assigned batch ID. It reads `python3 analysis/ledger.py show BATCH_ID --offset 0 --limit 35`, advances by the trailer and reduces the page size if an output is truncated. For individual oversized rows, it reads `python3 analysis/ledger.py fragment BATCH_ID MESSAGE_ID --offset 0` and advances through each character-offset trailer. It validates the staged result against the read-only ledger with `python3 analysis/accept.py BATCH_ID --validate-staged STAGED_FILE` before the atomic rename. Keep up to four workers active. The coordinator records each assignment with `python3 analysis/ops.py assign --batch BATCH_ID --worker AGENT_PATH`.
4. Record confirmed failures with `python3 analysis/ops.py fail --batch BATCH_ID --worker AGENT_PATH --reason REASON`. Observe service backoff. Preserve a validation rejection for correction before replacing an invalid worker artifact. Unseen rows remain pending or failed. Follow the production specification when the hard deadline is reached.

The state directory holds the input SHA-256 manifest, clinical reference hashes, SQLite ledger and assignment log. The export directory and the collector checkpoint are frozen inputs. From the repository root, `sha256sum -c analysis/state/inputs.sha256` rechecks the November snapshot. Initialize with `python3 analysis/ledger.py init` only when creating a ledger from scratch. Retain the existing ledger and batch files on resume. The packing_revision table records the consolidation of never-dispatched assignments starting with batch 185.

## Results and evidence

The [research database](../data/README.md) provides the corrected observations and links used to reproduce the full tables. The corrected working ledger under `analysis/state/` is the input to [aggregation](aggregate.py). Full computed tables are local under `analysis/results/`. [Exporting the reviewed subset](export_results.py) derives the root-level publication files. See [data availability](../docs/data-availability.md) for the exact selection.

The restricted database at `analysis/state/extraction.sqlite3` stores the source_linked_evidence view with source message IDs, account codes and exact spans with character offsets. Episode links and corrections have their own tables. The source path is `exports/covidlonghaulers/threads/f4800cde80622233/<message.thread>.json`. A message position of zero selects the post. A positive position selects the comment at position minus one. Resolve account codes in the account table. Evidence snippets and batch artifacts contain personal narratives and stay in the restricted workspace. The research copy links to the existing thread exports.
