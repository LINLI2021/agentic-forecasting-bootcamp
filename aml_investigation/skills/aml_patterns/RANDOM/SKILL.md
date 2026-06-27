# SKILL: RANDOM

## Pattern Signature
- Suspicious activity is present but does not fit a single, clean, structured typology (e.g., CYCLE, GATHER-SCATTER).
- Activity may contain elements of other patterns (e.g., a two-account cycle, a fan-in) but is embedded within a larger, more chaotic network of transactions.
- Flows appear erratic, involving a complex mix of payment formats, transaction sizes, and counterparties that lack a clear, overarching economic purpose.
- A high-risk transaction structure is observed in combination with critical missing information, such as unavailable entity details for a central account.

## Required Queries
- Query for and disprove more structured typologies (e.g., GATHER-SCATTER, CYCLE, BIPARTITE) before considering RANDOM.
- For key account pairs, query total transaction value in both directions to identify significant reciprocal flows that may invalidate simpler directional patterns.
- Query for entity information (e.g., business type) for central accounts; the absence of this data is a material risk factor.

## Decision Gates (Must Pass)
- Confirm that specific, structured typologies have been evaluated and definitively ruled out based on evidence.
- Confirm that sufficient residual risk indicators remain (e.g., high volume, erratic timing, lack of economic purpose) to classify the activity as laundering.
- If a sub-pattern is found, confirm that significant complicating factors (e.g., counter-flows, unrelated counterparties, large self-transfers) make it an incomplete description of the overall activity.

## False Positive Guard
- Verify that a plausible benign explanation (e.g., complex but legitimate business relationship) cannot account for the totality of the observed erratic behavior and risk indicators.

## False Negative Guard
- After disproving structured patterns, do not default to a benign conclusion. Explicitly evaluate for RANDOM if residual risk indicators remain.
- Do not dismiss high-risk signals from pre-computed summaries (e.g., `routing_summary`) even if direct queries show a smaller pattern; the discrepancy itself is a risk indicator.
- Treat the absence of entity information for a high-activity hub account as a significant risk factor, not as exonerating evidence.
- Do not anchor on a single plausible benign explanation; actively seek disconfirming evidence across the transaction history.

## Evidence Packaging
- State which specific, structured typologies were considered and explicitly detail the evidence used to rule them out.
- List the specific risk indicators that justify a laundering conclusion despite the lack of a clean structure (e.g., chaotic flows, high volume, missing entity data).
- If a sub-pattern was identified, describe it and explain why the overall activity is too complex or chaotic to be classified solely by that sub-pattern.
- Articulate why a potential benign explanation is insufficient to account for all observed suspicious behaviors.

## Common Confusions
- vs. CYCLE: A simple, suspicious back-and-forth between only two accounts without additional complexity should be classified as RANDOM.
- vs. GATHER-SCATTER: A hub-and-spoke shape that fails key tests (e.g., value preservation, temporal separation, balanced flows) should be classified as RANDOM if suspicious.
- vs. BIPARTITE: Simple reciprocal transfers between only two accounts, without distinct counterparty *groups*, should be classified as RANDOM if suspicious.
- vs. FAN-IN / FAN-OUT: If a simple fan pattern is complicated by significant counter-flows, self-transfers, or other chaotic activity, the overall pattern is likely RANDOM.
- vs. NONE: Use RANDOM when activity is suspicious but unstructured. Use NONE only when there is a lack of sufficient suspicious indicators to warrant a laundering classification.
