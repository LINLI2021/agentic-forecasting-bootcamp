# Antenna Tilt KPI Forecasting: Dataset Review Speaker Notes

These notes accompany `telecom-tilt-dataset-review-meeting.pptx`.
Regenerate both files with `python scripts/build_telecom_dataset_review_deck.py`.

## 1. Antenna Tilt KPI Forecasting

Open by stating that this is a data-readiness meeting, not a final model-selection meeting. The desired outcome is agreement on the first extract, the first KPI, the first sites and the owners for each data gap.

## 2. What we need to decide today

Ask the room to confirm these four decisions at the beginning. This keeps discussion focused. If a topic does not help make one of these decisions, park it for a later design session.

## 3. The forecast contract defines the dataset

Use this slide to align the group on the exact prediction task. Stress that actual activation is needed to align ground truth, while prediction issued time is the information cutoff.

## 4. Two questions require different evidence

This distinction prevents the meeting from rejecting a useful site-specific forecasting POC merely because causal tilt evidence is not yet sufficient. Question B is valuable, but it has a higher data requirement.

## 5. Minimum viable dataset

Walk through the join path. Ask the data owners to show one real example from a change record through to the corresponding KPI rows. A successful one-record trace is more useful than a broad field inventory with uncertain joins.

## 6. Dataset inventory

This is the working slide for the discussion. Replace placeholders live if possible. If a value is unknown, record the owner and due date rather than estimating it in the room.

## 7. Quality review

Use the four gates as the dataset acceptance checklist. Identity and time are the most important. A model cannot repair an incorrect cell mapping or an unknown activation timestamp.

## 8. Recommended first extract

Explain that site count and event count answer different questions. Five to twenty sites can support a site-specific forecasting POC. Historical tilt events are needed for stronger claims about tilt response.

## 9. Method ladder

Keep this discussion brief. The dataset meeting only needs to confirm that the data can support the method ladder. LightGBM is optional because a global model requires substantially more cross-site events.

## 10. Known risks

This slide establishes the interpretation boundaries. The most important message is that forecasting observed KPI is valid, while causal claims about tilt require additional controls and evidence.

## 11. Close with decisions, owners and dates

Do not end with only a verbal agreement. Fill in owners and dates. Confirm where the extract specification and issue log will be stored.

## 12. Appendix: minimum field checklist

Use this slide only if the discussion reaches field-level detail. It is a minimum schema, not a request to include every possible telecom counter in the first extract.

## 13. Appendix: glossary

Use this slide when terminology becomes a barrier. The key distinction for this meeting is site-specific forecasting versus a global cross-site model.
