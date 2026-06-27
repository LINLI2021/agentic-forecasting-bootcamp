# SKILL: CYCLE

## Pattern Signature
- A sequence of transactions creates a closed loop, where funds depart from an account and subsequently return to the same account through one or more intermediaries.
- The path must be traceable through a chain of transactions (A->B->C...->A).
- The cycle can involve any number of hops; short (A->B->A) and long (10+ hops) cycles are both valid.

## Required Queries
- Trace funds forward from the seed transaction's destination account, hop-by-hop, for a minimum of 5-7 hops or until the chain breaks.
- Trace funds backward from the seed transaction's source account to identify the ultimate source of funds.
- For each account in the identified chain, query for transactions to any previously visited account in the chain to detect loop closure.
- If a SQL query fails due to a schema error (e.g., 'no such column'), use `get_schema_info` to get the correct schema and retry the query.

## Decision Gates (Must Pass)
- A complete, verifiable path of transactions starting from an account and returning to the same account must be identified.
- If a multi-hop trace (minimum 5-7 hops) fails to find any return path to an account in the upstream chain, this pattern must be rejected.

## False Positive Guard
- Verify that the circular flow is not a result of legitimate, documented business activity, such as loan repayments to a financial entity that is also a customer, or refunds in a supply chain.
- Check for significant value loss at each hop. Legitimate cycles (e.g., revolving credit) may have predictable fees, while laundering may aim to preserve principal.

## False Negative Guard
- Do not conclude 'no cycle' after a shallow (1-3 hop) investigation. Persist in tracing funds for at least 5-7 hops, especially if 'CYCLE' is the trigger.
- If a simpler sub-pattern like STACK or GATHER-SCATTER is found, do not stop the investigation. Continue tracing to confirm or deny the larger CYCLE pattern.
- If a source account fans out to multiple destinations, trace the largest outflows from each destination to check for an indirect return path.
- A temporal break or dead end in one transaction path does not disprove a cycle. Investigate other parallel transaction paths from key intermediaries before concluding.

## Evidence Packaging
- List the full sequence of transaction IDs that form the closed loop, in chronological order.
- List the full sequence of account IDs in the cycle, starting and ending with the same account.
- State the total number of hops (transactions) in the identified cycle.
- Explicitly state which account initiated the cycle and received the funds back at the end.

## Common Confusions
- CYCLE vs. STACK: A STACK is a linear chain (A->B->C). A CYCLE is a closed loop (A->B->C->A). A STACK can be a segment of a larger CYCLE; always check for a return path before finalizing a STACK conclusion.
- CYCLE vs. GATHER-SCATTER: A hub account in a GATHER-SCATTER pattern can be a single node within a larger CYCLE. After identifying a hub, query if any scatter destinations send funds back to the gather sources.
- CYCLE vs. FAN-OUT: A FAN-OUT can be the initial layering step of a CYCLE. After identifying a FAN-OUT, trace the downstream activity of the largest recipients to check for a return path to the origin.
