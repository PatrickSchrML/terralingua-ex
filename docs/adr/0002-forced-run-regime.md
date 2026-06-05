---
status: accepted
---

# Forced-role runs use a fixed cohort with extended lifespan and no reproduction

In forced-role experiments, offspring do not inherit roles (see ADR-0001 and CONTEXT.md). Under default settings (`agent_lifespan=100`, reproduction enabled), the initial role-bearing cohort is dead by step 100 and the remaining ~2900 steps run on role-free offspring — making forced-role calibration impossible at the run lengths we want.

We considered (A) disabling reproduction and respawning with re-forcing, (B) keeping reproduction and re-forcing only at respawn, (C) extending lifespan and disabling reproduction so the initial cohort lives the full run, and (D) running forced experiments at very short horizons. We chose **C** for analytical simplicity: a fixed 20-being cohort with stable role labels for the full run, no offspring or respawn confounds, and a single uniform regime per run.

## Consequences

- Forced runs set `agent_lifespan = run length` (e.g. 3000) and `reproduction_allowed=False`.
- Forced and baseline are deliberately different ecological regimes — comparisons across them must be framed as "metrics calibrated on stable forced cohort vs. metrics applied to dynamic baseline population," not as a controlled comparison of role conditions.
- Forced runs produce no offspring — Phase 2b's inheritance and lineage analyses run on baseline data only.
