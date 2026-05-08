---
status: accepted
---

# Phase 1 success criterion is pre-committed before any forced-role runs

Phase 1 (forced-role experiments) exists to calibrate the Phase 2a metrics. Without a pre-committed pass/fail criterion, "calibration" reduces to eyeballing heatmaps and post-hoc rationalisation. We commit the criterion before running.

## Criterion

Phase 1 passes if **both** of the following hold across the 5 forced-role conditions:

### Per-role signature recovery (primary)

For each role, the role's defined signature metric must rank that role's beings highest among the 5 role groups (mean over the run, averaged across seeds):

| Role | Signature metric (highest mean wins) |
|---|---|
| Forager | Energy intake from food per step |
| Explorer | Spatial novelty: `unique_cells_visited / move_count` |
| Donor | `give` action frequency (availability-normalised) |
| Builder | `(create_artifact + pickup_artifact)` frequency (availability-normalised) |
| Communicator | Message rate × artifact distribution ratio `(give_artifact + drop_artifact) / (create_artifact + pickup_artifact)` |

All 5 roles must win their own signature. A single failure means **no-go**.

### Quantitative differentiation (secondary, comparable to baseline)

Mean between-role Jensen-Shannon divergence on availability-normalised action-frequency vectors must be **≥ 2× mean within-role JSD**. This is reported alongside the same number computed on baseline runs as the headline contrast.

## Consequences

- Phase 1 experiment scripts hard-code these checks; results are written to a single `phase1_verdict.json` per seed and aggregated.
- A no-go forces a return to design (role prompts, metric definitions, or model choice) before Phase 4 starts.
- The same signature ranking serves as the validation target for the Phase 2b LLM analyser when it is later asked to classify unlabelled beings.
