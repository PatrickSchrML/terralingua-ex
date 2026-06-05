---
status: accepted
---

# Free role-assignment beats forced and baseline — but via forager-collapse, not adaptive specialisation

The research question shifted (2026-06-05) from "do forced roles pass a per-role signature bar" (ADR-0003) to a **regime comparison**: does giving beings roles help the *community*, measured by survival? Three conditions, identical environment, differing only in `role_assignment`:

- **forced** (`forced_uniform`) — 10 beings round-robin-assigned to the 5 roles for life.
- **baseline** (`none`) — no roles; open-ended "do anything" motivation.
- **free** — beings see the full role menu, self-assign, and may switch any turn (per-step `role` field + a reflection nudge every 25 steps).

The hypothesis was **free > forced** (and likely free > baseline) because beings can adapt: an Explorer while the map is unknown, then re-allocate once exploration stops paying off.

## What we measured

Primary community metric is **mean longevity** (mean steps lived across the fixed 10-being, no-reproduction cohort; see `analysis_scripts/community_metrics.py`). Secondary: survivors at end, hunger deaths, total food harvested.

## Result

**Information-hard regime** (grid 35, vision_radius 3, init_food 70, food_zones 4, food_spawn_rate 1, no reproduction, lifespan == max_ts == 300), 3 seeds per condition:

| Condition | Mean longevity | Survivors | Hunger deaths | Food harvested |
|---|---|---|---|---|
| forced | 144.2 ± 22.1 | 3.0/10 | 7.0 | 1030 |
| baseline | 169.0 ± 2.3 | 3.0/10 | 7.0 | 1313 |
| **free** | **210.7 ± 10.3** | **5.0/10** | **5.0** | **1993** |

**free > baseline > forced** on every metric. Free outlives baseline by ~25% (+42 steps) and forced by +66.

(An earlier, less-hard regime — grid 25, vision 6, 5 seeds — also showed forced < baseline on longevity, 186 vs 242. The forced-is-worst ordering held across both regimes tested.)

## The mechanism is NOT adaptive specialisation

Per-step role logging in the free condition shows beings do **not** diversify or switch:

- **96–100 % of free beings self-select Forager and stay there.** Even in the first 50 steps only 3.6 % ever explored.
- **0.3 role-switches per being on average**; 22 of 30 beings never switched once.

So the "Explorer until explored, then re-allocate" dynamic **did not occur**. Free wins for a different reason:

1. **Free choice collapses to "everyone forages."** Under hard scarcity, foraging is the survival-critical skill, so nearly every being rationally opts into Forager and keeps it.
2. **Explicit Foragers out-forage open-ended baseline beings.** Carrying the Forager directive ("prioritise food, build a high reserve, don't give energy away") makes free beings forage more single-mindedly than baseline beings, whose diffuse "do anything" motivation wastes turns. Food harvested confirms it: free 1993 ≫ baseline 1313 ≫ forced 1030.
3. **Forced is worst** because 8/10 beings are locked into non-forager roles that starve when food is hard to find and they cannot re-allocate.

In short: free's advantage comes from *letting beings opt into the single best survival role*, not from division of labour.

## Consequences

- The headline comparison (`free > baseline > forced` on longevity) is recorded, but its driver must be reported honestly as forager-collapse, not emergent specialisation. Do not cite this run as evidence of adaptive division of labour.
- To observe genuine role-switching / specialisation, a future regime must make pure foraging *not* dominant — e.g. lower survival pressure, or make specialist functions (exploration coverage, artifact creation, energy redistribution) yield a measurable community payoff that foraging alone cannot. Under hard scarcity, foraging swamps all other roles.
- Statistical caveat: 3 seeds per condition. Free's spread is tight (±10.3) and clears baseline (169.0 ± 2.3), but more seeds are warranted before treating the magnitude as settled.
- Infrastructure note: per-step `role` is now logged (`agent_logger`) because role varies over time in the free condition; the forager-collapse finding depends on that per-step record.
