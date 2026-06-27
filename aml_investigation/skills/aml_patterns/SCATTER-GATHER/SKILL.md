# SKILL: SCATTER-GATHER

## Pattern Signature
- A one-to-many 'scatter' phase where a primary source account or coordinated group of source accounts distributes funds to multiple distinct intermediary accounts.
- A many-to-one 'gather' phase where the multiple intermediary accounts subsequently consolidate funds into a single destination account.
- The scatter phase must temporally precede the gather phase.
- The flow of funds is predominantly unidirectional from the source(s) to the destination.

## Required Queries
- Identify the primary source account(s) and query their outgoing transactions to confirm distribution to at least two distinct intermediary accounts.
- For each identified intermediary, query their incoming transactions to verify funding from the common source(s).
- Query the outgoing transactions from the intermediary accounts to confirm they converge on a single, common destination account.
- If routing summaries indicate a high-degree scatter/gather not found on seed accounts, query for the account with the highest in/out degree within the case window to locate the central node.

## Decision Gates (Must Pass)
- The pattern must involve at least two distinct intermediary accounts that receive funds from the source and send funds to the destination.
- If a single intermediary accounts for the vast majority (>90%) of the funds transferred from the primary source to the destination, the pattern is not SCATTER-GATHER; classify as STACK.
- The 'scatter' and 'gather' phases must be supported by transaction evidence. If only the gather phase is present and suspicious, classify as FAN-IN.

## False Positive Guard
- If the primary 'scatter' source is a high-volume entity consistent with a legitimate payment processor or exchange, verify that the subsequent 'gather' activity is independently suspicious before classifying.
- Do not classify as SCATTER-GATHER if the flow is not unidirectional (e.g., significant reciprocal flows exist between intermediaries and the destination); consider BIPARTITE or CYCLE instead.

## False Negative Guard
- If direct queries on seed accounts contradict high-degree structural features from a routing summary (e.g., `max_out_degree` > 50), you must investigate the discrepancy. Do not dismiss the router's data; expand the search to find the high-degree node.
- Do not dismiss the pattern if intermediary accounts show complex activity like self-transfers or two-way flows; these can be obfuscation techniques co-mingled with the laundering flow.
- If a single, common source account is not found, assess if multiple source accounts funded the intermediary layer in a coordinated manner (e.g., clustered in time) before ruling out the scatter phase.
- Ensure investigation depth is sufficient. Analyze at least one hop upstream from the intermediaries and one hop downstream from the destination to confirm the full pattern.

## Evidence Packaging
- List the primary source account(s) that initiated the scatter phase.
- Identify the multiple distinct intermediary accounts, providing at least two examples.
- State the final destination account where funds were gathered.
- Provide transaction counts or volume totals to substantiate the scatter (one-to-many) and gather (many-to-one) flows.
- If there was a discrepancy between initial queries and routing data, explain how it was resolved and which account was the true high-degree node.

## Common Confusions
- STACK: A linear chain (A->B->C) involving only one primary intermediary. Use STACK if a single pass-through account dominates the flow.
- FAN-IN: A many-to-one consolidation of funds. This pattern applies if the 'gather' phase is present and suspicious, but a coordinated 'scatter' phase from a common source is absent.
- BIPARTITE/CYCLE: These patterns involve significant reciprocal (two-way) fund flows. SCATTER-GATHER is a fundamentally unidirectional (one-way) pattern.
