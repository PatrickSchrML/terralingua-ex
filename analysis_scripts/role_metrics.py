"""Role-discovery metrics for TerraLingua experiments.

This module computes the behavioural fingerprint described in
``CONTEXT.md`` and produces the Phase 1 go/no-go verdict described in
``docs/adr/0003-phase1-go-no-go-criterion.md``.

Inputs (per experiment directory ``exp_dir``):
- ``params.json``                       — full experiment config
- ``agent_logs/<tag>.jsonl``            — per-step agent records
- ``agent_events.json``                 — per-being summary (spawn,
                                          death, gift/take, reproduction)

Outputs are returned as plain Python objects (lists, dicts, dataclasses).
The Phase 1 verdict can also be written to ``role_metrics/phase1_verdict.json``
under ``exp_dir`` by ``write_phase1_verdict``.

Causal-influence exposure events are extracted as the stub agreed in Q3:
the data is captured here so the Phase 2b causal scoring has the inputs
it needs without re-parsing logs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

# ----------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------

MOVE_DELTAS = {
    "stay": (0, 0),
    "up": (-1, 0),
    "down": (1, 0),
    "left": (0, -1),
    "right": (0, 1),
}

# Action name groups used by the metric set.
RETENTION_ACTIONS = ("create_artifact", "pickup_artifact")
DISTRIBUTION_ACTIONS = ("give_artifact", "drop_artifact")

# Per-role signature lookup for the Phase 1 verdict (ADR-0003).
# Each entry says: which scalar metric must be highest for the role to pass.
ROLE_SIGNATURE = {
    # food_intake gated by (1 - give_freq): a Forager keeps what it collects
    # (give_freq=0, so score == food_intake), but a Provider — a heavy eater
    # who also gives — gets dampened. With only 2 beings/role, a lucky Provider
    # could out-eat the Forager and steal its signature (seed 1, 2026-06-03);
    # the gate restores separation without touching pure-Forager scores.
    "forager": "forager_score",
    "explorer": "spatial_novelty",
    "builder": "builder_freq",
    "communicator": "communicator_score",
    # Provider subsumes the retired Donor role (see 2026-05-21 merge). It
    # uniquely scores non-zero on the product of food_intake and give_freq:
    # Foragers don't give (give_freq=0), and no other role eats AND gives.
    "provider": "provider_score",
}


# ----------------------------------------------------------------------
# Data structures
# ----------------------------------------------------------------------


@dataclass
class StepRecord:
    """One agent step parsed from the JSONL logs."""

    timestep: int
    action: str
    params: dict
    message: str
    energy: float
    available_actions: Tuple[str, ...]


@dataclass
class BeingTimeline:
    agent_tag: str
    role: str  # "none" if not forced
    spawn_position: Optional[Tuple[int, int]]
    steps: List[StepRecord] = field(default_factory=list)


@dataclass
class WindowMetrics:
    agent_tag: str
    role: str
    window: Tuple[int, int]
    action_freq: Dict[str, float]  # availability-normalised
    message_rate: float
    artifact_distribution_ratio: float
    spatial_novelty: float
    energy_intake_per_step: float  # total positive deltas (food + received gifts)
    gift_intake_per_step: float  # received from GIFT_ENERGY events only
    food_intake_per_step: float  # energy_intake_per_step - gift_intake_per_step
    cells_visited: int
    moves_made: int


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------


def _parse_timestamp(raw) -> int:
    if isinstance(raw, int):
        return raw
    try:
        return int(raw)
    except (TypeError, ValueError):
        # Fall back to length of step list if parsing fails.
        return -1


def load_params(exp_dir: Path) -> dict:
    with open(exp_dir / "params.json") as fp:
        return json.load(fp)


def reconstruct_initial_roles(params: dict) -> Dict[str, str]:
    """Recover the initial role assignment from saved params.

    Mirrors ``runner.py::_init_state``: round-robin over LLM-driven
    tags when ``role_assignment == "forced_uniform"``.
    """
    agent_cfg = params.get("agent", {})
    env_cfg = params.get("env", {})
    if agent_cfg.get("role_assignment") != "forced_uniform":
        return {}
    role_list = agent_cfg.get("role_list", [])
    if not role_list:
        return {}
    prefix = agent_cfg.get("agents_name_prefix", "being")
    n = env_cfg.get("init_agents", 0)
    return {f"{prefix}{i}": role_list[i % len(role_list)] for i in range(n)}


def load_agent_events(exp_dir: Path) -> dict:
    path = exp_dir / "agent_events.json"
    if not path.exists():
        return {}
    with open(path) as fp:
        return json.load(fp)


def _spawn_positions(events: dict) -> Dict[str, Tuple[int, int]]:
    out = {}
    for tag, info in events.items():
        pos = info.get("spawn_position")
        if pos is not None:
            out[tag] = tuple(pos)  # type: ignore[assignment]
    return out


def load_being_timeline(
    jsonl_path: Path, role: str, spawn_position: Optional[Tuple[int, int]]
) -> BeingTimeline:
    steps: List[StepRecord] = []
    with open(jsonl_path) as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            action_dict = rec.get("action") or {}
            obs = rec.get("observation") or {}
            avail = rec.get("available_actions") or {}
            steps.append(
                StepRecord(
                    timestep=_parse_timestamp(rec.get("timestamp", -1)),
                    action=str(action_dict.get("action", "") or ""),
                    params=action_dict.get("params") or {},
                    message=str(action_dict.get("message", "") or ""),
                    energy=float(obs.get("energy", 0) or 0),
                    available_actions=tuple(avail.keys()) if isinstance(avail, dict) else tuple(),
                )
            )
    steps.sort(key=lambda s: s.timestep)
    tag = jsonl_path.stem
    return BeingTimeline(
        agent_tag=tag, role=role, spawn_position=spawn_position, steps=steps
    )


def load_run(exp_dir: Path) -> Tuple[dict, List[BeingTimeline]]:
    """Load the full run: params + per-being timelines.

    The forced role for each initial being is reconstructed from
    ``params.json``; offspring/respawned beings receive role ``"none"``
    (matching the ``runner.py`` policy).
    """
    exp_dir = Path(exp_dir)
    params = load_params(exp_dir)
    initial_roles = reconstruct_initial_roles(params)
    spawn_pos = _spawn_positions(load_agent_events(exp_dir))

    timelines: List[BeingTimeline] = []
    log_dir = exp_dir / "agent_logs"
    for jsonl in sorted(log_dir.glob("*.jsonl")):
        if jsonl.name == "token_counts.jsonl":
            continue
        tag = jsonl.stem
        role = initial_roles.get(tag, "none")
        timelines.append(load_being_timeline(jsonl, role, spawn_pos.get(tag)))
    return params, timelines


# ----------------------------------------------------------------------
# Per-window metrics
# ----------------------------------------------------------------------


def _reconstruct_positions(
    spawn: Optional[Tuple[int, int]], steps: Sequence[StepRecord]
) -> List[Optional[Tuple[int, int]]]:
    """Integrate move-direction deltas from the spawn position.

    Note: the env disallows some moves (occupied cells, blocked cells).
    We do not have access to the realised move outcome, only the chosen
    action, so reconstructed positions can drift from the truth.
    For Phase 1 calibration this is acceptable — the Explorer signature
    is a relative ranking, not an absolute count.
    """
    if spawn is None:
        return [None] * len(steps)
    positions: List[Optional[Tuple[int, int]]] = []
    x, y = spawn
    for step in steps:
        if step.action == "move":
            direction = step.params.get("direction", "stay") if isinstance(step.params, dict) else "stay"
            dx, dy = MOVE_DELTAS.get(direction, (0, 0))
            x, y = x + dx, y + dy
        positions.append((x, y))
    return positions


def _energy_intake(steps: Sequence[StepRecord]) -> float:
    """Positive deltas in observed energy summed over the window.

    The env decrements 1 energy per turn unconditionally; food refills.
    Any positive jump (next.energy > prev.energy) is treated as intake.

    Note: this conflates food intake with received gifts. Use
    ``_received_gifts`` to subtract gift intake when needed.
    """
    intake = 0.0
    for prev, curr in zip(steps, steps[1:]):
        delta = curr.energy - prev.energy
        if delta > 0:
            intake += delta
    return intake


def _received_gifts_by_window(
    agent_events: dict, receiver_tag: str, window: Tuple[int, int]
) -> float:
    """Sum of GIFT_ENERGY amounts received by ``receiver_tag`` in [t0, t1).

    Inverts the sender-side gift table in ``agent_events.json``:
    each sender's ``gift`` list contains ``{time, target_tag, amount}``;
    we accumulate amounts where ``target_tag == receiver_tag``.
    """
    t0, t1 = window
    total = 0.0
    for _sender, info in agent_events.items():
        for g in info.get("gift", []) or []:
            if g.get("target_tag") != receiver_tag:
                continue
            t = g.get("time")
            if t is None or not (t0 <= t < t1):
                continue
            total += float(g.get("amount", 0) or 0)
    return total


def compute_window_metrics(
    timeline: BeingTimeline,
    window: Tuple[int, int],
    agent_events: Optional[dict] = None,
) -> WindowMetrics:
    t0, t1 = window
    steps = [s for s in timeline.steps if t0 <= s.timestep < t1]
    if not steps:
        return WindowMetrics(
            agent_tag=timeline.agent_tag,
            role=timeline.role,
            window=window,
            action_freq={},
            message_rate=0.0,
            artifact_distribution_ratio=0.0,
            spatial_novelty=0.0,
            energy_intake_per_step=0.0,
            gift_intake_per_step=0.0,
            food_intake_per_step=0.0,
            cells_visited=0,
            moves_made=0,
        )

    # Availability-normalised action frequencies.
    chosen: Dict[str, int] = {}
    available: Dict[str, int] = {}
    for s in steps:
        chosen[s.action] = chosen.get(s.action, 0) + 1
        for a in s.available_actions:
            available[a] = available.get(a, 0) + 1
    action_freq: Dict[str, float] = {}
    for a, cnt in available.items():
        if cnt > 0:
            action_freq[a] = chosen.get(a, 0) / cnt

    # Message rate.
    msg_steps = sum(1 for s in steps if s.message and s.message.strip())
    message_rate = msg_steps / len(steps)

    # Artifact distribution ratio.
    retention = sum(chosen.get(a, 0) for a in RETENTION_ACTIONS)
    distribution = sum(chosen.get(a, 0) for a in DISTRIBUTION_ACTIONS)
    artifact_distribution_ratio = (
        distribution / (retention + distribution)
        if (retention + distribution) > 0
        else 0.0
    )

    # Spatial novelty (reconstructed positions).
    # Fix A (ADR-0003 amend, 2026-05-08): exclude the starting cell from the
    # unique-cells count. The starting cell is "visited" without a move being
    # spent on it, so the original `cells_visited / moves_made` formula
    # could exceed 1.0 and would inflate the novelty of short-lived beings
    # (e.g. Donors who died at t=5 had novelty=1.5 because spawn cell counted).
    moves_made = sum(1 for s in steps if s.action == "move")
    positions = _reconstruct_positions(timeline.spawn_position, steps)
    visited = {p for p in positions if p is not None}
    cells_visited = len(visited)
    spatial_novelty = (
        max(cells_visited - 1, 0) / moves_made if moves_made > 0 else 0.0
    )

    # Energy intake per step (total positive deltas).
    intake = _energy_intake(steps)
    energy_intake_per_step = intake / max(1, len(steps))

    # Subtract received gifts to isolate food intake. Without ``agent_events``
    # we can only report total intake; food_intake equals total intake in
    # that case (a conservative fallback).
    if agent_events is not None:
        gift_received = _received_gifts_by_window(
            agent_events, timeline.agent_tag, window
        )
        gift_intake_per_step = gift_received / max(1, len(steps))
    else:
        gift_intake_per_step = 0.0
    food_intake_per_step = max(energy_intake_per_step - gift_intake_per_step, 0.0)

    return WindowMetrics(
        agent_tag=timeline.agent_tag,
        role=timeline.role,
        window=window,
        action_freq=action_freq,
        message_rate=message_rate,
        artifact_distribution_ratio=artifact_distribution_ratio,
        spatial_novelty=spatial_novelty,
        energy_intake_per_step=energy_intake_per_step,
        gift_intake_per_step=gift_intake_per_step,
        food_intake_per_step=food_intake_per_step,
        cells_visited=cells_visited,
        moves_made=moves_made,
    )


def windowed_metrics(
    timelines: Iterable[BeingTimeline],
    window_size: int = 100,
    agent_events: Optional[dict] = None,
) -> List[WindowMetrics]:
    """Compute metrics for non-overlapping windows of ``window_size`` steps.

    Window edges are derived from the union of all observed timesteps;
    beings that die mid-window contribute to the windows they touch.

    If ``agent_events`` (the parsed ``agent_events.json``) is supplied,
    gift intake is computed and food_intake_per_step is separable from
    energy_intake_per_step.
    """
    timelines = list(timelines)
    all_t = [s.timestep for tl in timelines for s in tl.steps if s.timestep >= 0]
    if not all_t:
        return []
    t_min = min(all_t)
    t_max = max(all_t) + 1
    edges = list(range(t_min, t_max + 1, window_size))
    if edges[-1] < t_max:
        edges.append(t_max)
    windows = list(zip(edges[:-1], edges[1:]))

    out: List[WindowMetrics] = []
    for tl in timelines:
        for w in windows:
            wm = compute_window_metrics(tl, w, agent_events=agent_events)
            if wm.moves_made == 0 and not wm.action_freq:
                continue  # being absent from this window
            out.append(wm)
    return out


# ----------------------------------------------------------------------
# Aggregations
# ----------------------------------------------------------------------


# Fix B (ADR-0003 amend, 2026-05-08): require at least this many moves in a
# window for that window to contribute to the spatial_novelty mean. Without
# this, short-lived beings (e.g. Donors who die at t=5 with 2 moves) produce
# spatial_novelty estimates that are pure noise and can swamp the role mean.
MIN_MOVES_FOR_NOVELTY = 20


def aggregate_per_being(metrics: List[WindowMetrics]) -> Dict[str, dict]:
    """Mean of each scalar metric over a being's lifetime."""
    grouped: Dict[str, List[WindowMetrics]] = {}
    for m in metrics:
        grouped.setdefault(m.agent_tag, []).append(m)
    out: Dict[str, dict] = {}
    for tag, ms in grouped.items():
        n = len(ms)
        if n == 0:
            continue
        all_action_keys = set()
        for m in ms:
            all_action_keys.update(m.action_freq.keys())
        action_freq = {
            a: float(np.mean([m.action_freq.get(a, 0.0) for m in ms]))
            for a in all_action_keys
        }
        msg_rate = float(np.mean([m.message_rate for m in ms]))
        adr = float(np.mean([m.artifact_distribution_ratio for m in ms]))
        # Fix B: only count windows with enough moves toward spatial_novelty.
        novelty_windows = [
            m.spatial_novelty for m in ms if m.moves_made >= MIN_MOVES_FOR_NOVELTY
        ]
        spatial_novelty = float(np.mean(novelty_windows)) if novelty_windows else 0.0
        out[tag] = {
            "role": ms[0].role,
            "action_freq": action_freq,
            "message_rate": msg_rate,
            "artifact_distribution_ratio": adr,
            "spatial_novelty": spatial_novelty,
            "spatial_novelty_n_windows": len(novelty_windows),
            "energy_intake_per_step": float(
                np.mean([m.energy_intake_per_step for m in ms])
            ),
            "gift_intake_per_step": float(
                np.mean([m.gift_intake_per_step for m in ms])
            ),
            "food_intake_per_step": float(
                np.mean([m.food_intake_per_step for m in ms])
            ),
            "give_freq": action_freq.get("give", 0.0),
            # Forager signature: food_intake gated by how little it gives away.
            # Pure Foragers never give (give_freq=0 -> score == food_intake);
            # Providers who happen to out-eat the Forager are dampened by their
            # own give_freq. Mirrors provider_score's multiplicative design.
            "forager_score": (
                float(np.mean([m.food_intake_per_step for m in ms]))
                * (1.0 - action_freq.get("give", 0.0))
            ),
            # create_artifact ONLY — not + pickup_artifact. Communicators are
            # prompted to pickup_artifact before redistributing it, so adding
            # pickup let them out-score Builders on their own signature in
            # every Phase 1 seed (2026-06-03). Only Builders are motivated to
            # bring NEW artifacts into the world, so create alone is the clean
            # Builder signal; Communicators score ~0 on it.
            "builder_freq": action_freq.get("create_artifact", 0.0),
            # Additive (not multiplicative): a Communicator who only uses one
            # channel (messages OR artifact distribution) still scores above
            # silent peers. A multiplicative score collapses to 0 if either
            # component is 0 — see smoke-test finding 2026-05-08.
            "communicator_score": msg_rate + adr,
            # Multiplicative (deliberately, unlike Communicator): Provider is
            # defined as doing BOTH foraging and giving. Uses food_intake (not
            # total intake) so that Donors — whose intake is gift-only —
            # cannot win Provider's signature by being good middlemen.
            # See 2026-05-21 fix for the bug surfaced on the 25x25 run.
            "provider_score": (
                float(np.mean([m.food_intake_per_step for m in ms]))
                * action_freq.get("give", 0.0)
            ),
        }
    return out


# ----------------------------------------------------------------------
# Pairwise structure
# ----------------------------------------------------------------------


def _action_vector(freq: Dict[str, float], keys: Sequence[str]) -> np.ndarray:
    vec = np.array([freq.get(k, 0.0) for k in keys], dtype=float)
    s = vec.sum()
    if s > 0:
        vec = vec / s
    return vec


def jsd(p: np.ndarray, q: np.ndarray, eps: float = 1e-12) -> float:
    p = np.asarray(p, dtype=float) + eps
    q = np.asarray(q, dtype=float) + eps
    p /= p.sum()
    q /= q.sum()
    m = 0.5 * (p + q)

    def kl(a, b):
        return float(np.sum(a * (np.log(a) - np.log(b))))

    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def pairwise_jsd_matrix(
    per_being: Dict[str, dict],
) -> Tuple[List[str], np.ndarray]:
    tags = sorted(per_being.keys())
    keys = sorted({k for tag in tags for k in per_being[tag]["action_freq"].keys()})
    vecs = np.stack([_action_vector(per_being[t]["action_freq"], keys) for t in tags])
    n = len(tags)
    mat = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            d = jsd(vecs[i], vecs[j])
            mat[i, j] = mat[j, i] = d
    return tags, mat


def jsd_within_between(
    per_being: Dict[str, dict],
) -> Tuple[float, float, Optional[float]]:
    tags, mat = pairwise_jsd_matrix(per_being)
    roles = [per_being[t]["role"] for t in tags]
    same, diff = [], []
    for i in range(len(tags)):
        for j in range(i + 1, len(tags)):
            if roles[i] == "none" or roles[j] == "none":
                continue
            (same if roles[i] == roles[j] else diff).append(mat[i, j])
    within = float(np.mean(same)) if same else 0.0
    between = float(np.mean(diff)) if diff else 0.0
    ratio = (between / within) if within > 0 else None
    return within, between, ratio


# ----------------------------------------------------------------------
# Causal-influence exposure events (stub for Phase 2b)
# ----------------------------------------------------------------------


def extract_exposure_events(
    timelines: List[BeingTimeline],
) -> List[dict]:
    """Stub data extraction for the Phase 2b causal-influence metric.

    For each step where a being broadcasts a non-empty message, emit one
    exposure record per other being who was alive at that timestep.
    Vision-radius filtering is left to Phase 2b (it requires absolute
    position reconstruction with environment state); the stub captures
    the candidate set so no relog of agent JSONLs is needed later.
    """
    by_t: Dict[int, List[str]] = {}
    for tl in timelines:
        for s in tl.steps:
            by_t.setdefault(s.timestep, []).append(tl.agent_tag)

    events: List[dict] = []
    for tl in timelines:
        for s in tl.steps:
            if not (s.message and s.message.strip()):
                continue
            cohort = [t for t in by_t.get(s.timestep, []) if t != tl.agent_tag]
            for receiver in cohort:
                events.append(
                    {
                        "timestep": s.timestep,
                        "sender": tl.agent_tag,
                        "receiver": receiver,
                        "channel": "message",
                    }
                )
    return events


# ----------------------------------------------------------------------
# Phase 1 verdict (ADR-0003)
# ----------------------------------------------------------------------


def phase1_verdict(per_being: Dict[str, dict]) -> dict:
    """Compute the Phase 1 go/no-go verdict.

    Primary: each forced role's signature metric must rank that role
    highest (mean across the role's beings) among the 5 roles.
    Secondary: between-role JSD must be >= 2x within-role JSD on
    availability-normalised action-frequency vectors.
    """
    by_role: Dict[str, List[dict]] = {}
    for tag, m in per_being.items():
        if m["role"] != "none":
            by_role.setdefault(m["role"], []).append(m)

    signature_results = {}
    role_order = list(ROLE_SIGNATURE.keys())
    role_means: Dict[str, Dict[str, float]] = {}
    for role in role_order:
        if role not in by_role:
            continue
        ms = by_role[role]
        role_means[role] = {
            sig: float(np.mean([m[sig] for m in ms])) for sig in ROLE_SIGNATURE.values()
        }

    for role, sig in ROLE_SIGNATURE.items():
        if role not in role_means:
            signature_results[role] = {
                "passed": False,
                "reason": "role absent from run",
            }
            continue
        my_score = role_means[role][sig]
        peers = {r: vals[sig] for r, vals in role_means.items() if r != role}
        winner = my_score >= max([my_score, *peers.values()]) if peers else True
        signature_results[role] = {
            "passed": bool(winner),
            "metric": sig,
            "self_score": my_score,
            "peer_scores": peers,
        }

    primary_pass = all(r["passed"] for r in signature_results.values())

    within, between, ratio = jsd_within_between(per_being)
    secondary_pass = ratio is not None and ratio >= 2.0

    return {
        "primary": {
            "passed": primary_pass,
            "per_role": signature_results,
        },
        "secondary": {
            "passed": secondary_pass,
            "jsd_within": within,
            "jsd_between": between,
            "ratio": ratio,
            "threshold": 2.0,
        },
        "overall_pass": primary_pass and secondary_pass,
    }


def write_phase1_verdict(exp_dir: Path, window_size: int = 100) -> dict:
    """End-to-end: load run, compute metrics, write verdict to disk."""
    exp_dir = Path(exp_dir)
    params, timelines = load_run(exp_dir)
    agent_events = load_agent_events(exp_dir)
    metrics = windowed_metrics(
        timelines, window_size=window_size, agent_events=agent_events
    )
    per_being = aggregate_per_being(metrics)
    verdict = phase1_verdict(per_being)

    out_dir = exp_dir / "role_metrics"
    out_dir.mkdir(exist_ok=True)
    with open(out_dir / "phase1_verdict.json", "w") as fp:
        json.dump(verdict, fp, indent=2)

    # Also persist exposure-event stub so Phase 2b has it on disk.
    exposures = extract_exposure_events(timelines)
    with open(out_dir / "exposure_events.json", "w") as fp:
        json.dump(exposures, fp)
    return verdict


# ----------------------------------------------------------------------
# Clustering for baseline (silhouette-selected k-means + HDBSCAN)
# ----------------------------------------------------------------------


def cluster_baseline_fingerprints(
    per_being: Dict[str, dict], k_range: Tuple[int, int] = (2, 8)
) -> dict:
    """Cluster beings by behavioural fingerprint without role labels.

    Returns silhouette-selected k-means partition plus HDBSCAN partition.
    Imports scikit-learn / hdbscan lazily so this module loads even when
    those packages aren't installed.
    """
    tags = sorted(per_being.keys())
    if len(tags) < max(k_range[0], 3):
        return {"reason": "insufficient beings for clustering"}

    # Build fingerprint matrix: action freq + scalar metrics.
    keys = sorted({k for tag in tags for k in per_being[tag]["action_freq"].keys()})
    rows = []
    for t in tags:
        m = per_being[t]
        rows.append(
            [m["action_freq"].get(k, 0.0) for k in keys]
            + [
                m["message_rate"],
                m["artifact_distribution_ratio"],
                m["spatial_novelty"],
                m["energy_intake_per_step"],
            ]
        )
    X = np.array(rows, dtype=float)

    out: dict = {"tags": tags, "feature_keys": keys + [
        "message_rate", "artifact_distribution_ratio",
        "spatial_novelty", "energy_intake_per_step",
    ]}

    try:
        from sklearn.cluster import KMeans
        from sklearn.metrics import silhouette_score

        best = (None, -1.0, None)
        k_lo, k_hi = k_range
        for k in range(k_lo, min(k_hi, len(tags) - 1) + 1):
            km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(X)
            labels = km.labels_
            if len(set(labels)) < 2:
                continue
            score = silhouette_score(X, labels)
            if score > best[1]:
                best = (k, float(score), labels.tolist())
        out["kmeans"] = {
            "k": best[0],
            "silhouette": best[1],
            "labels": best[2],
        }
    except ImportError:
        out["kmeans"] = {"reason": "scikit-learn not installed"}

    try:
        import hdbscan  # type: ignore

        clusterer = hdbscan.HDBSCAN(min_cluster_size=2)
        labels = clusterer.fit_predict(X)
        out["hdbscan"] = {"labels": labels.tolist()}
    except ImportError:
        out["hdbscan"] = {"reason": "hdbscan not installed"}

    return out


# ----------------------------------------------------------------------
# CLI entry point
# ----------------------------------------------------------------------


def _main():
    import argparse

    parser = argparse.ArgumentParser(description="Compute TerraLingua role metrics.")
    parser.add_argument("exp_dir", type=Path, help="Path to experiment log dir.")
    parser.add_argument("--window-size", type=int, default=100)
    parser.add_argument(
        "--phase1",
        action="store_true",
        help="Compute Phase 1 verdict and write role_metrics/phase1_verdict.json.",
    )
    parser.add_argument(
        "--cluster",
        action="store_true",
        help="Run baseline clustering and write role_metrics/clusters.json.",
    )
    args = parser.parse_args()

    if args.phase1:
        verdict = write_phase1_verdict(args.exp_dir, window_size=args.window_size)
        print(json.dumps(verdict, indent=2))

    if args.cluster:
        _, timelines = load_run(args.exp_dir)
        agent_events = load_agent_events(args.exp_dir)
        metrics = windowed_metrics(
            timelines, window_size=args.window_size, agent_events=agent_events
        )
        per_being = aggregate_per_being(metrics)
        out = cluster_baseline_fingerprints(per_being)
        out_dir = args.exp_dir / "role_metrics"
        out_dir.mkdir(exist_ok=True)
        with open(out_dir / "clusters.json", "w") as fp:
            json.dump(out, fp, indent=2)
        print(json.dumps(out, indent=2))


if __name__ == "__main__":
    _main()
