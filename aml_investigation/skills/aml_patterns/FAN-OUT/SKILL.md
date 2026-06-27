# SKILL: FAN-OUT

## Pattern Signature
- A single source account sends funds to multiple, distinct destination accounts within a defined period.
- The core pattern is the one-to-many dispersal of funds, regardless of the value distribution among transactions.
- The source account acts as a distribution hub for funds, which may have been received from an unobserved or singular source.

## Required Queries
- Query for all outgoing transactions from the source account to determine the number of distinct counterparties and total value dispersed.
- Query for incoming transactions to the source account to check for a preceding, coordinated 'gather' phase from multiple sources.

## Decision Gates (Must Pass)
- The source account must have sent funds to at least three distinct external counterparties.
- If a coordinated 'gather' phase from multiple distinct sources is observed immediately preceding the dispersal, and the value is passed through, classify as GATHER-SCATTER instead.
- If the seed transaction is an outbound payment, and both gather and scatter phases are present, the primary pattern must be FAN-OUT. The gather phase is secondary context.

## False Positive Guard
- Do not automatically dismiss a fan-out as benign just because it occurs between business or corporate entities (B2B).
- Verify that the dispersal is not attributable to legitimate, documented payroll, supplier payments, or payment processing activity that aligns with the customer's stated business profile.

## False Negative Guard
- Do not dismiss a fan-out pattern solely because one transaction accounts for a majority of the value. A skewed value distribution is a feature of the pattern, not a reason for dismissal.
- A structural fan-out must be identified as the `pattern_type` even if the final laundering determination is pending. Do not classify as `NONE` simply because a benign explanation seems possible.
- If entity information for the source account is missing, a high-degree fan-out (e.g., >5 counterparties) is sufficient structural evidence to proceed with a laundering conclusion.

## Evidence Packaging
- State the exact number of distinct destination accounts.
- Report the total value and number of transactions comprising the fan-out.
- Explicitly confirm that the source of funds was checked and that a preceding, coordinated 'gather' phase was not found or was deemed incidental.
- If value distribution is highly skewed, report the value of the largest transaction and its percentage of the total outflow.

## Common Confusions
- vs. GATHER-SCATTER: If a clear, temporally preceding 'gather' phase from multiple sources is observed, the pattern is GATHER-SCATTER. However, if the seed transaction is part of the outbound flow, you must classify the pattern as FAN-OUT and describe the inbound flow as context.
- vs. STACK: A single high-value layering transaction within a broader fan-out does not change the primary pattern. Classify the overall structure as FAN-OUT and describe the layering transaction as a key feature.
- vs. BIPARTITE: Prefer FAN-OUT if the activity is dominated by a single distribution hub. BIPARTITE requires two distinct and segregated groups of accounts (sources and destinations) with minimal overlap, which is a more complex structure.
