# Data dictionary

## From text to accounts

A **thread** consists of one selected post and its saved comments. A **membership** is one thread’s inclusion under one query. A **message** is one post or comment. An **observation** is one coded finding attached to one message. A message may carry several observations, including repeated features with different timing or response. A **distinct account** is one non-null author ID, deduplicated across posts, comments and query groups. Missing IDs never link writers.

The [frozen vocabulary and schema](../analysis/protocol-v1.md#vocabulary) enumerate the codes for symptoms, timing, appraisal, context, function and treatment. A denotes persistent bodily alarm, B diffuse bodily discomfort and C heightened internal bodily awareness. For example, `air_hunger` refers to breathlessness while `breathing_awareness` describes attention to breathing. `pem` denotes post-exertional malaise. The timing code `post_infection_onset` records reported timing. Modifier codes describe changes with exercise, posture, heat, cognitive effort or engagement. `treatment_use` records personal therapeutic use.

An **assertion** is `clear` (unambiguous support), `interpreted` (reasonably inferred support), `uncertain` (ambiguous) or `denied` (explicit personal absence). Silence is unknown. **Provenance** is `direct` for the writer’s description or `endorsement` for agreement with an identifiable contextual referent. Either can be clear. **Inclusive** combines clear and interpreted support.

An **episode** groups observations of a coherent presentation within a message. Across messages the analysis joins same-account episodes through supported narrative links. Unresolved timing leaves an observation isolated. Inclusive joins admit clear and interpreted links. A connected presentation supports co-reporting without establishing exact simultaneity.

## Public tables

| File | Columns and interpretation |
|---|---|
| [Coverage](../results/coverage.csv) | Each `domain,measure,count` row has its own unit. Collection rows describe the snapshot, documented scan rows the broader archive, query rows memberships, message and batch rows processing status, thread rows completion, and link rows unresolved episode references. |
| [Reporting units](../results/reporting_units.csv) | `measure,count` distinguishes processed and fully reviewed accounts from accounts or messages with any observation. Observations and episode links count records. Unattributable counts are messages or observations with a missing account ID. |
| [Features](../results/feature_counts.csv) | `feature` is the protocol code. Published rows use `highest_inclusive_overlap=all`, `support=inclusive`, `provenance=any`. `distinct_accounts` deduplicates writers, `relevant_messages` deduplicates messages and `observations` counts coded entries. `unattributable_messages` is the subset of relevant messages lacking an account ID. |
| [Overlap](../results/overlap.csv) | In the frozen production table, `core_count` is an exact category. `highest_coherent_accounts` counts each account’s largest supported core set in one presentation. `account_ever_accounts` uses the union across that account’s history. Each distribution separately partitions the `distinct_relevant_accounts_denominator`, which includes accounts with only associated, uncertain or denied observations. |
| [Core combinations](../results/core_combinations.csv) | `core_features` names a set under the specified `support`. `account_ever` counts accounts ever reporting the set. `coherent_contains` requires all listed features in a presentation and allows additional domains. `coherent_exact_presentation` requires exactly that core set somewhere. `coherent_exact_at_highest` also requires the set to attain the account’s maximum. Ties can contribute to multiple pattern rows. |
| [Co-reporting matrix](../results/coreporting_matrix.csv) | Row `feature` and column feature codes identify a pair. Each cell counts distinct accounts supporting both in an inclusive coherent presentation. The diagonal counts the individual feature. |
| [Associated combinations](../results/associated_combinations.csv) | `feature_1`, `feature_2` and optional `feature_3` identify the selected pair or triple. `coherent_accounts` counts distinct accounts with that set in a presentation. |
| [Three-core extensions](../results/three_core_extensions.csv) | `additional_feature` is a selected feature beyond ABC. `coherent_accounts` counts accounts with ABC and that feature together. |
| [Treatment reports](../results/treatment_response.csv) | `treatment` gives a selected intervention, `name_scope=named` and `highest_inclusive_overlap=all`. `response_or_actual_use` distinguishes actual use, reported outcome or an adverse effect. The four count columns have the same units as the feature table. Unknown means the response was unspecified. One account may report different outcomes. |

For the current companion, sum the **account_ever_accounts** exact categories at or above each threshold. At least two domains gives 1,604 + 545 = 2,149 distinct accounts. Applying the same calculation to **highest_coherent_accounts** gives 1,027 + 146 = 1,173 with at least two in one supported presentation. Each published percentage specifies its denominator.

The [account-history pair matrix](companion/tables/history_pairs.csv) uses the same feature codes as the original matrix. A cell counts each account with inclusive support for both features anywhere in its selected history. The [three-domain history extensions](companion/tables/history_triple_features.csv) use the 545 accounts reporting A, B and C across that history. Each account can contribute to multiple additional features.
