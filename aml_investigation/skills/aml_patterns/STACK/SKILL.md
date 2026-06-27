# SKILL: STACK

## Pattern Signature
- A sequential, unidirectional flow of funds through a minimum of three distinct accounts (e.g., A -> B -> C).
- The core activity is layering, moving funds from an origin through intermediary accounts to a destination.
- The chain may be preceded by a fan-in (gathering of funds) or followed by a fan-out (scattering of funds).

## Required Queries
- Trace transactions backward from the seed sender's account to identify the source of funds for at least two hops.
- Trace transactions forward from the seed receiver's account to identify the ultimate destination of funds.
- Query all transactions for each account in the potential chain to verify the chronological sequence of the specific funds being layered.

## Decision Gates (Must Pass)
- Confirm a coherent, sequential path of transactions connecting at least three distinct accounts.
- A two-hop chain (e.g., A -> B -> C) is sufficient to meet the minimum length requirement.
- Verify the flow of funds along the identified path is predominantly unidirectional.

## False Positive Guard
- Verify the chain is not a known, legitimate payment flow for the involved entities (e.g., a standard supply chain payment from a customer to a manufacturer to a parts supplier).

## False Negative Guard
- Do not disqualify a STACK if transaction amounts are not identical at each hop; value changes to obscure the trail are common.
- Do not disqualify a STACK because accounts in the chain have other, unrelated transactions. Focus on isolating the specific fund flow under investigation.
- Do not disqualify a STACK due to moderate time gaps between hops. Layering can be spread across hours or days.
- If an intermediary account has pre-existing funds or unrelated flows that break a simple chronological sort, focus on tracing a plausible path for the specific funds from the initial layering stage.
- If all routed primary and backup skills are invalidated, you must test the pattern suggested by the `trigger_label` before concluding `NONE`.

## Evidence Packaging
- List the sequence of account numbers that form the stack (e.g., Account 800B3D000 -> Account 801BB7D10 -> Account 808444690).
- Provide the transaction IDs, dates, and amounts for each transfer that constitutes a hop in the chain.
- State the total length of the chain (number of accounts) and the total value traced through the primary path.

## Common Confusions
- STACK vs. BIPARTITE: A linear chain (A->B->C) is a STACK. If the accounts at the ends of the chain also act as hubs for other accounts, prioritize STACK if the seed transaction is part of the core sequential flow. BIPARTITE requires a broader, distributed group-to-group flow, not just a single chain with fan-in/fan-out.
- STACK vs. GATHER-SCATTER: If a GATHER-SCATTER hub funds a sequential chain (A->B->C) and the seed transaction is part of that chain, the primary pattern is STACK. The GATHER-SCATTER activity is the funding mechanism, not the core typology.
- STACK vs. RANDOM: A chain involving three distinct accounts (a two-hop chain) is the minimum requirement for a STACK. Do not downgrade to RANDOM if this minimum structural evidence is present.
