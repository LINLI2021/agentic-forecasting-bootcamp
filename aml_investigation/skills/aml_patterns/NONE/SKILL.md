# SKILL: NONE

## Pattern Signature
- Activity is plausibly benign or unsupported by enough suspicious evidence.
- Observed topology alone does not establish laundering.
- No specific laundering typology is adequately supported within the investigation window.

## Required Queries
- Query profile and business context for any account that appears to act as a hub.
- If topology looks suspicious, test at least one concrete laundering hypothesis before settling on `NONE`.
- If volume or degree is extreme, validate the signal with targeted detail queries rather than assuming the data is benign or bad.

## Decision Gates (Must Pass)
- Use `NONE` only when no laundering pattern is sufficiently supported or when a plausible benign explanation remains stronger than the suspicious interpretation.
- Self-to-self activity alone is not enough for laundering, but it also does not cancel suspicious external flows.
- Do not use `NONE` simply because evidence is incomplete if the available evidence still supports a specific suspicious pattern.
- Require a specific benign explanation and explicit rejection of the strongest suspicious alternative before finalizing `NONE`.

## False Positive Guard
- Do not conclude laundering based solely on shape or volume when a clear benign explanation fits.
- Extreme volume or profile mismatch is not proof of laundering by itself.
- Self-to-self transfers are often benign, but do not let them hide suspicious external flows on the same account.

## False Negative Guard
- Before concluding `NONE`, explicitly test whether a specific typology fits the seed-linked evidence.
- Do not assume missing KYC or extreme activity is automatically benign.
- If routing or prior queries suggest strong structure, investigate the discrepancy before defaulting to `NONE`.
- If the evidence clearly matches a typology's key characteristic, do not let a partial benign explanation for one dominant transaction erase the remaining suspicious structure.
- If structured patterns fail but suspicion still remains, prefer `RANDOM` over `NONE`.

## Evidence Packaging
- State the benign explanation or the exact reason no suspicious pattern could be confirmed.
- If suspicious patterns were considered and rejected, say which gates failed.
- State why the benign explanation is stronger than the strongest remaining suspicious interpretation.
- Document any unresolved risk factors or KYC concerns without overstating them as laundering.

## Common Confusions
- vs. suspicious hub patterns: legitimate processors and treasury accounts can resemble `FAN-IN`, `FAN-OUT`, or `GATHER-SCATTER`.
- vs. `RANDOM`: use `RANDOM` when activity is still suspicious but does not cleanly fit another pattern.
- vs. `STACK` / `CYCLE`: use a specific typology when a verifiable chain or loop is actually supported.
