# SKILL: BIPARTITE

## Pattern Signature
- The structure consists of two distinct and largely segregated groups of accounts (Group A and Group B).
- A directional flow of funds exists from Group A to Group B.
- Transactions *within* Group A and *within* Group B are minimal compared to the flow *between* the groups.
- The structural segregation of the two groups is the primary suspicious indicator, even if other red flags like high velocity are absent.

## Required Queries
- Identify the counterparties of the seed transaction's sender to form a candidate Group A.
- Identify the counterparties of the seed transaction's receiver to form a candidate Group B.
- Verify that the account sets for Group A and Group B are largely disjoint with minimal to no overlap.
- Quantify the value of transactions flowing from Group A to Group B (inter-group flow).
- Quantify the value of transactions occurring within Group A and within Group B (intra-group flow).

## Decision Gates (Must Pass)
- Confirm the existence of two distinct, non-overlapping sets of transacting accounts.
- Confirm that the primary suspicious activity is the flow of funds *between* these two groups, not within them.
- The segregation of the two groups must be the most accurate description of the network structure.

## False Positive Guard
- If a single account acts as a clear pass-through hub, collecting from one set of accounts and distributing to another, classify as GATHER-SCATTER instead.
- Do not dismiss the pattern based on a generic explanation of 'payables/receivables'; a specific, verifiable business model (e.g., payment processor) is required to override the structural suspicion.

## False Negative Guard
- Do not stop an investigation after identifying a simpler sub-pattern like FAN-IN or FAN-OUT; always investigate the other side of the seed transaction for a corresponding opposing structure.
- Do not reject the pattern solely because the monetary value of inter-group transactions is lower than intra-group volume. The structural segregation is the key indicator.
- Minor intra-group transactions or self-transactions do not invalidate the pattern if a dominant, segregated flow between the two groups is the primary behavior.
- If initial queries do not confirm the pattern but the routing summary provides strong evidence (e.g., high 'bipartite_cross_edges' count), broaden the investigation before concluding the pattern is absent.

## Evidence Packaging
- Explicitly list the accounts identified as members of the source group (Group A) and the destination group (Group B).
- State that the two groups were confirmed to be distinct and segregated.
- Provide the approximate total value of funds flowing from Group A to Group B.
- Contrast the inter-group flow with the (minimal) intra-group flow to justify the BIPARTITE classification.

## Common Confusions
- vs. GATHER-SCATTER: Use GATHER-SCATTER if a single account is the clear nexus for both collection and distribution. Use BIPARTITE for interactions between two distinct groups, not activity centered on a single pass-through hub.
- vs. FAN-IN/FAN-OUT: These are often components of a BIPARTITE structure. A fan-out hub sending to a fan-in hub, where their respective counterparties are segregated, is a classic BIPARTITE pattern.
- vs. STACK: STACK is a linear, sequential chain of transactions (A->B->C). BIPARTITE is a parallel structure where one group of accounts funds another.
