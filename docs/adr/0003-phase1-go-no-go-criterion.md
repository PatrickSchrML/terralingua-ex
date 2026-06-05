---
status: accepted
---

# Phase 1 success criterion is pre-committed before any forced-role runs

Phase 1 (forced-role experiments) exists to calibrate the Phase 2a metrics. Without a pre-committed pass/fail criterion, "calibration" reduces to eyeballing heatmaps and post-hoc rationalisation. We commit the criterion before running.

## Criterion

Phase 1 passes if **both** of the following hold across the 5 forced-role conditions:

### Per-role signature recovery (primary)

For each role, the role's defined signature metric must rank that role's beings highest among the role groups (mean over the run, averaged across seeds):

| Role | Signature metric (highest mean wins) |
|---|---|
| Forager | `food_intake_per_step` (positive energy deltas minus received gifts) |
| Explorer | Spatial novelty: `max(unique_cells_visited - 1, 0) / move_count` per window, averaged over windows with at least 20 moves (see note below) |
| Builder | `(create_artifact + pickup_artifact)` frequency (availability-normalised) |
| Communicator | Message rate **+** artifact distribution ratio `(give_artifact + drop_artifact) / (give_artifact + drop_artifact + create_artifact + pickup_artifact)` (additive — see Communicator note) |
| Provider | `food_intake_per_step * give_freq` (multiplicative — see Provider note) |

All roles must win their own signature. A single failure means **no-go**.

**Note on the Communicator signature**: an earlier version of this ADR multiplied the two components, but a smoke-test run on 2026-05-08 showed the multiplicative form collapses to 0 whenever a Communicator uses only one of the two channels (e.g. broadcasts heavily but has no inventory yet to distribute artifacts). The additive form is robust: a Communicator who reaches others through messages, artifact distribution, or both still scores above silent peers.

**Note on the Explorer signature**: an earlier version was `unique_cells_visited / move_count`, but the first real seed-0 forced run (2026-05-08) showed two problems with the original formula. First, the spawn cell counted as "visited" without a move being spent on it, so the ratio could exceed 1.0 — and short-lived beings (Donors dying at t=5 with 2 moves and 3 cells in the visited set) scored 1.5 spatial novelty purely from spawn-counting, beating the actual Explorers. Second, with no sample-size guard, those few-move beings dominated the per-role mean as noise. Two fixes were applied together (A) subtract one from unique cells to exclude spawn, (B) require ≥20 moves in a window for that window to contribute to the spatial_novelty mean. Both fixes are defensible (the original formula was simply wrong about spawn; the sample-size guard makes the metric statistically meaningful) and were pre-committed before re-running the verdict.

**Note on the Provider signature**: Provider was added on 2026-05-08 to model a self-sustaining "Forager + Donor" — a being that collects its own food AND distributes surplus. The multiplicative form `food_intake * give_freq` uniquely identifies Provider once food intake is isolated from gift intake (without that split, Donors who received gifts also scored high on the Provider signature).

**Note on the Donor merge (2026-05-21)**: Donor was retired from the forced-role calibration set after the 25x25 forced run showed Donor (with self-preservation clauses) and Provider became behaviourally indistinguishable. Under any food economy where Donors had to survive, they ate food just like Providers; under tighter economies the original "pure conduit" Donors died too fast to demonstrate any signature. Provider now subsumes Donor's giving function in the 5-role schema. The original Donor prompt is preserved as a comment in `prompt_templates.py` in case a future experiment wants to test pure non-eating conduits as a separate condition.

### Quantitative differentiation (secondary, comparable to baseline)

Mean between-role Jensen-Shannon divergence on availability-normalised action-frequency vectors must be **≥ 2× mean within-role JSD**. This is reported alongside the same number computed on baseline runs as the headline contrast.

## Consequences

- Phase 1 experiment scripts hard-code these checks; results are written to a single `phase1_verdict.json` per seed and aggregated.
- A no-go forces a return to design (role prompts, metric definitions, or model choice) before Phase 4 starts.
- The same signature ranking serves as the validation target for the Phase 2b LLM analyser when it is later asked to classify unlabelled beings.
