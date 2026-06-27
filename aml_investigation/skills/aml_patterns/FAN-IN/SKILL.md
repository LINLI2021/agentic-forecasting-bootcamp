# SKILL: FAN-IN

## Pattern Signature
- Multiple distinct source accounts transfer funds to a single destination account.
- The flow is predominantly unidirectional (inbound) to the destination account.
- A subsequent outflow (scatter or fan-out phase) is not a required component for this pattern.

## Required Queries
- If the trigger is 'FAN-IN', the first query must aggregate inflows to the seed transaction's receiver account to count distinct senders and total value.
- Perform initial aggregate queries on both the sender and receiver of the seed transaction to compare their structural roles (in-degree vs. out-degree) before committing to an investigation path.

## Decision Gates (Must Pass)
- The destination account must receive funds from a significant number of distinct sources (e.g., >5).
- A high degree of convergence (e.g., >10 distinct sources) is a strong indicator of laundering, even if the transactions are spread over several days and do not exhibit high velocity.
- The activity must lack a clear economic purpose that justifies consolidation from numerous disparate sources.

## False Positive Guard
- Rule out legitimate commercial activity, such as a merchant account receiving customer payments, a payment processor, or a corporate treasury account consolidating funds from known subsidiaries.
- If a subset of inflows has a benign explanation (e.g., regular payments from one business partner), isolate that flow and re-evaluate the remaining transactions for a separate fan-in pattern.
- If a strong fan-in is followed by a temporally distinct fan-out with significant value preservation (inflow ≈ outflow), classify as GATHER-SCATTER instead.

## False Negative Guard
- Do not dismiss a high-degree fan-in as benign solely because there are no immediate or significant outflows. Fund accumulation itself can represent the placement or layering stage.
- Do not default to a benign conclusion based only on the recipient's entity type (e.g., 'Corporation') without assessing other risk factors, such as the nature of the source accounts.
- Before concluding 'NONE', re-examine initial routing summary features. A high 'max_in_degree' signal (>10) must be explicitly investigated and explained.
- Do not classify a structurally confirmed FAN-IN as 'NONE' simply because entity information is unavailable; the lack of information for a high-volume account is a risk factor.

## Evidence Packaging
- State the total number of distinct source accounts and the total value consolidated into the central destination account.
- Specify the time frame over which the fund consolidation occurred.
- Document the identity of the central destination account.
- Explicitly address and provide reasoning for ruling out plausible benign explanations.

## Common Confusions
- FAN-IN vs. GATHER-SCATTER: GATHER-SCATTER is a two-stage pattern requiring a subsequent scatter phase with value preservation (inflow ≈ outflow) and clear temporal ordering (gather before scatter). If these conditions are not met, classify the collection phase as FAN-IN.
- FAN-IN vs. BIPARTITE: FAN-IN converges on a single destination account. BIPARTITE involves a group of senders transferring to a distinct group of receivers. If funds are overwhelmingly directed to one dominant hub, it is a FAN-IN.
