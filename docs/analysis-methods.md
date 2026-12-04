# Methods and limitations

## Collection

The source is the November 2026 export of r/covidlonghaulers collected through Arctic Shift. The documented scan covered 123,510 post records and retained 102,510 distinct subreddit posts. Matching 11 phrases in the title or body produced 21,010 memberships across 17,140 unique threads (16.7% of 102,510 retained posts). All matching posts were selected. All 364,009 saved comments in those threads are eligible, including brief replies and comments without a query term. Exported posts date from July 24, 2020 through November 25, 2026 UTC. The finished indexes establish selection and rank. The analysis uses each canonical thread once as primary material.

Source inventory found 964 threads flagged for possible comment gaps and 1,983 saved replies without their original parent in the local corpus. Archive gaps may occur beyond the flagged threads. The source contains 32,401 non-null author IDs and 2,147 messages with no account ID. The corpus contains 565 threads without saved comments. Review covered all 381,149 saved messages in 2,681 batches. Some archived messages end abruptly. Linked images and external pages were outside the text snapshot. Archive availability, filtering, and the post-level phrase boundary limit what the collection can capture. [Coverage table](../results/coverage.csv)

## Extraction and counting

Disjoint assignments use native Codex GPT-6.2-Sol workers with medium reasoning and the default service configuration. The coordinator uses the same model and reasoning. Each readable post and saved comment has one primary assignment. From batch 185 onward, larger assignments reduce repeated setup and retain the same source messages and extraction rules. Split threads carry parent context. From batch 19 onward, explicit links to the same writer’s exported posts or comments can supply additional continuity evidence. Context-only passages add no primary observations. Each accepted worker output includes every reviewed primary ID and source-linked evidence for each finding.

The three core domains are persistent bodily alarm, diffuse bodily discomfort, and heightened internal bodily awareness. The inclusive count accepts clear reports and reasonably interpreted informal descriptions, including contextual endorsements within their stated scope. When a writer reports a relevant symptom and attributes it to another condition or describes it as predating COVID-19, the evidence retains that context. Uncertain evidence and explicit denials appear separately. Unmentioned features remain unknown. Fatigue, PEM, cognitive complaints, sleep disturbance and cognitive anxiety are descriptive. No value on those features changes the overlap count.

The existing author ID is the practical proxy for an individual. The analysis counts accounts once per feature or combination, preserves source references and reports unattributable observations separately. An account's highest overlap uses the largest supported core set within a coherent presentation. The count describes reported features and carries no diagnostic or severity interpretation. Presentations combine statements only when the text supports narrative continuity. Exact dates and simultaneity may be unavailable. Account-ever counts can combine features across different reported presentations. The denominator for the mutually exclusive overlap categories is the set of accounts with at least one extracted observation, including accounts with only associated features, uncertain observations or denials. Tables distinguish relevant messages, observations and accounts. Feature counts by highest overlap use the account’s extracted history. The three-core extensions require the added feature within the same supported presentation. The overlap composition table retains all tied highest patterns while counting each account once.

A treatment entry records personal use of a reported intervention. Named products, named procedures and identifiable approaches are summarized separately from class-only reports. Outcomes can overlap within an account or treatment across courses. From batch 15 onward the assignment prompt explicitly distinguishes incidental exposure from therapeutic use and regimen effects from individual effects. Missing outcomes remain unknown. Reported targets vary and can include comorbid symptoms. Co-intervention and outcome details are retained in the restricted evidence.

Co-reporting cells and combination counts require support within a coherent same-account presentation. Counts describe which symptoms appeared together in written accounts. The table treats explicit denial and unknown as distinct and avoids using either to fill a positive co-reporting cell. The observed patterns do not establish clinical subtypes.

Aggregation encountered 18 links whose recorded presentation reference had no matching set of observations. Those links contributed no joins. The coverage table records this count separately from message review status.

## Quality and interpretation

Automatic checks compare the native worker tool outputs with the assigned source rows. Accepted records are validated against assigned IDs, account mappings, exact spans, permitted codes, and complete primary review. A bounded source check examines headline matches, contextual endorsements, interpreted findings and messages with no extracted findings. Corrections retain the original value and the reason. The run has no measured sensitivity or precision and no independent clinical verification.

The production run began December 2 at 00:58 UTC and finished December 4, 2026 UTC. A subscription limit interrupted review on December 3. The four interrupted batches were reviewed and accepted after resumption.

The Reddit accounts are self-selected and the thread sample is query-selected. The results describe reporting in the collection. They cannot establish population prevalence, diagnosis, insular dysfunction, a causal mechanism or treatment efficacy.

## Production record

The coordinator and up to four native workers used GPT-6.2-Sol with medium reasoning. Workers inherited the coordinator settings. Run metadata records Standard speed requested and default service configuration used. SQLite persisted message assignments, accepted observations and episode links. Each accepted batch retained its original result file and checksum. Repacking affected only assignments still awaiting dispatch.

The restricted correction history records 44 observation corrections and four episode-link corrections. Checks addressed therapeutic intent, responses attributed to combined regimens, ambiguous references, timing, duplicate histories and clarity of bodily-awareness descriptions. The retained ledger incorporates these changes. Original batch files alone do not reproduce the corrected totals. [Counting definitions](data-dictionary.md) · [Reproduction](reproducibility.md)
