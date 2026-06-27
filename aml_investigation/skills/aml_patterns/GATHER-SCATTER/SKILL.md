# SKILL: GATHER-SCATTER

## Pattern Signature
- A central hub account receives funds from multiple distinct sources ('gather' phase).
- The same hub account sends funds to multiple distinct destinations ('scatter' phase).
- Total inbound value is comparable to total outbound value, indicating a pass-through function.
- The set of inbound counterparties is largely or entirely distinct from the set of outbound counterparties.

## Required Queries
- For the primary account of interest, count distinct inbound and outbound counterparties.
- Calculate the total value of inbound ('gather') and outbound ('scatter') transactions for the hub account.
- Determine the degree of overlap between the set of inbound and outbound counterparties.
- Analyze the timestamps of gather vs. scatter transactions to understand their temporal relationship (sequential, overlapping, or concurrent).

## Decision Gates (Must Pass)
- The activity must involve a single, primary hub account with many-in (e.g., >3) and many-out (e.g., >3) flows.
- The pass-through rate (total outbound / total inbound) must be high, typically over 80%.
- If the core structure is a single pass-through hub, this pattern MUST be prioritized over BIPARTITE, regardless of counterparty group segregation.

## False Positive Guard
- Verify the activity is inconsistent with the customer's stated business profile (e.g., a sole proprietorship acting as a high-volume payment processor).
- Rule out legitimate business models that resemble this pattern, such as payroll processing or payment aggregation, by checking entity types and business descriptions.

## False Negative Guard
- Do not invalidate the pattern solely because gather and scatter phases are concurrent or interleaved. The many-in, pass-through, many-out structure is the primary signal.
- A strict temporal separation where all gathering precedes all scattering is a strong indicator but is not a mandatory requirement.
- The presence of obfuscating self-transfers should be noted as a risk factor but does not invalidate the underlying gather-scatter structure.

## Evidence Packaging
- Identify the central hub account ID.
- State the count of distinct inbound senders and the total gathered amount.
- State the count of distinct outbound receivers and the total scattered amount.
- Quantify the pass-through percentage.
- Explicitly state the degree of overlap between inbound and outbound counterparty sets.
- Describe the temporal relationship of the gather and scatter phases (e.g., sequential, overlapping).

## Common Confusions
- vs. BIPARTITE: A single-hub, many-in/many-out flow is GATHER-SCATTER, even if source and destination groups are completely separate. Reserve BIPARTITE for more complex structures with multiple hubs or distinct intermediary layers connecting two groups.
- vs. RANDOM: If a clear many-in, pass-through, many-out structure exists, classify as GATHER-SCATTER even if the timing is interleaved. Do not default to RANDOM unless no central hub structure is discernible.
