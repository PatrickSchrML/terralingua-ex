"""Community-level performance metrics for comparing experimental regimes.

The role-discovery research line compares ecological *conditions* — forced
roles vs. baseline (no roles), and later free/self-assigned roles. The
hypothesis is that a division of labour lets the community sustain its
members better, so the headline measure is **mean longevity**: the average
number of steps a being survives across the fixed cohort.

This module is deliberately separate from ``role_metrics`` (which scores
per-role behavioural signatures). Here we ask a community-level question:
*does this regime keep the cohort alive longer than another?*

Primary metric:
  mean_longevity  -- mean age (steps lived) across the cohort.

Secondary metrics:
  survivors       -- beings that reached end-of-run ("old age"), i.e. did
                     not starve. Reported as count and fraction.
  hunger_deaths   -- beings that died of hunger (the failure mode).
  total_food      -- summed food intake across the cohort (productivity);
                     gifts received are excluded so redistribution is not
                     double-counted as production.

All longevity/survival figures come from ``agent_events.json`` (exact
spawn/death records). ``total_food`` reuses ``role_metrics`` so the
food-vs-gift split is consistent with the Phase 1 verdict.

Usage:
  # single run
  python -m analysis_scripts.community_metrics logs/phase1_forced_seed0

  # aggregate a set of seeds under one label
  python -m analysis_scripts.community_metrics --label forced \\
      logs/phase1_forced_seed0 logs/phase1_forced_seed1 ...

  # compare two regimes (each a glob of seed dirs)
  python -m analysis_scripts.community_metrics --compare \\
      --forced 'logs/phase1_forced_seed*' \\
      --baseline 'logs/phase1_baseline_seed*'
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path
from typing import Dict, List

import numpy as np

from analysis_scripts import role_metrics as rm


def community_metrics(exp_dir: Path) -> dict:
    """Compute community-performance metrics for a single run directory."""
    events = rm.load_agent_events(exp_dir)
    if not events:
        raise FileNotFoundError(f"No agent_events.json in {exp_dir}")

    ages = [float(e.get("age", 0) or 0) for e in events.values()]
    reasons = [str(e.get("death_reason", "") or "") for e in events.values()]
    n = len(events)

    survivors = sum(1 for r in reasons if r == "old age")
    hunger_deaths = sum(1 for r in reasons if r == "hunger")

    # Total food harvested (productivity), gifts excluded so a Provider
    # handing energy around is not counted as new production. food_intake
    # is a per-step rate per window; multiply by the being's realised
    # lifespan to recover total intake, then sum over the cohort.
    total_food = 0.0
    try:
        _, timelines = rm.load_run(exp_dir)
        per = rm.aggregate_per_being(
            rm.windowed_metrics(timelines, window_size=50, agent_events=events)
        )
        for tag, m in per.items():
            age = float(events.get(tag, {}).get("age", 0) or 0)
            total_food += m.get("food_intake_per_step", 0.0) * age
    except Exception:  # pragma: no cover - productivity is best-effort
        total_food = float("nan")

    return {
        "n_beings": n,
        "mean_longevity": float(np.mean(ages)) if ages else 0.0,
        "median_longevity": float(np.median(ages)) if ages else 0.0,
        "survivors": survivors,
        "survivor_frac": survivors / n if n else 0.0,
        "hunger_deaths": hunger_deaths,
        "total_food": total_food,
    }


def aggregate(dirs: List[Path]) -> dict:
    """Aggregate community metrics across seed directories (mean +/- std)."""
    rows = [community_metrics(d) for d in dirs]
    keys = ["mean_longevity", "survivors", "survivor_frac", "hunger_deaths", "total_food"]
    out: Dict[str, dict] = {"n_runs": len(rows), "per_seed": {}}
    for d, r in zip(dirs, rows):
        out["per_seed"][d.name] = r
    for k in keys:
        vals = np.array([r[k] for r in rows], dtype=float)
        out[k] = {"mean": float(np.nanmean(vals)), "std": float(np.nanstd(vals))}
    return out


def _expand(patterns: List[str]) -> List[Path]:
    paths: List[Path] = []
    for p in patterns:
        matched = sorted(glob.glob(p))
        paths.extend(Path(m) for m in matched) if matched else paths.append(Path(p))
    return [p for p in paths if p.exists()]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dirs", nargs="*", help="run directories (or globs)")
    ap.add_argument("--label", default=None, help="label for an aggregate of dirs")
    ap.add_argument("--compare", action="store_true", help="compare two regimes")
    ap.add_argument("--forced", default=None, help="glob of forced-run dirs")
    ap.add_argument("--baseline", default=None, help="glob of baseline-run dirs")
    args = ap.parse_args()

    if args.compare:
        forced = aggregate(_expand([args.forced])) if args.forced else None
        baseline = aggregate(_expand([args.baseline])) if args.baseline else None
        delta = None
        if forced and baseline:
            fm = forced["mean_longevity"]["mean"]
            bm = baseline["mean_longevity"]["mean"]
            delta = {
                "mean_longevity_forced": fm,
                "mean_longevity_baseline": bm,
                "forced_minus_baseline": fm - bm,
                "forced_beats_baseline": fm > bm,
            }
        print(json.dumps({"forced": forced, "baseline": baseline, "verdict": delta}, indent=2))
        return

    dirs = _expand(args.dirs)
    if not dirs:
        ap.error("no run directories given")
    if len(dirs) == 1 and not args.label:
        print(json.dumps(community_metrics(dirs[0]), indent=2))
    else:
        print(json.dumps({"label": args.label, **aggregate(dirs)}, indent=2))


if __name__ == "__main__":
    main()
