#!/bin/bash
# Phase 1 free-role (self-assignment) run for the role-discovery research line.
#
# Third condition alongside forced and baseline. Beings see the FULL role
# menu in their system prompt and choose which role to play, switching as the
# situation changes (per-step `role` field + a periodic reflection nudge every
# role_reprompt_interval steps). Hypothesis: adaptive self-assignment beats
# both forced roles (rigid) and baseline (no roles), because a being can be an
# Explorer while the map is unknown, then re-allocate once exploration stops
# paying off.
#
# Environment is identical to run_forced.sh / run_baseline.sh (same info-hard
# regime, fixed no-reproduction cohort) so the three conditions differ only in
# role_assignment.
#
# Local model via vLLM. Expects vLLM serving Qwen/Qwen3.6-35B-A3B on at least
# one of the ports listed below.
#
# Usage: bash role_experiments/run_free.sh <seed_index>
#   e.g.  bash role_experiments/run_free.sh 0

set -euo pipefail

# Activate the conda env so the env's bin/ (which provides ffmpeg used by the
# post-run video stitch) is on PATH for the python subprocess.
CONDA_BASE="${CONDA_BASE:-/Users/patrick/miniforge3}"
CONDA_ENV="${CONDA_ENV:-terralinguia}"
# shellcheck source=/dev/null
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "${CONDA_ENV}"

SEED_IDX="${1:-0}"
EXP_NAME="phase1_free_seed${SEED_IDX}"

python main.py \
    `# Experiment` \
    --exp_name              "${EXP_NAME}" \
    --exp_description       "Phase 1 free-role (self-assignment) run, seed ${SEED_IDX}" \
    --max_ts                300 \
    \
    `# Agent LLM (local vLLM)` \
    --model                 "QWEN3.6A3" \
    --ports                 9000 9001 9002 9003 9010 9011 9012 \
    \
    `# Roles (free: beings see the full menu and self-assign/switch each turn;` \
    `# a reflection nudge every 25 steps forces deliberate reconsideration)` \
    --role_assignment       "free" \
    --role_reprompt_interval 25 \
    \
    `# Agents` \
    --exogenous_motivation  "base" \
    --genome                "ocean_5" \
    --max_history           1 \
    --internal_memory_size  150 \
    --use_internal_memory \
    --use_inventory \
    --no-use_colors \
    \
    `# Environment — identical to forced/baseline (info-hard, fixed cohort)` \
    --grid_size             35 \
    --init_agents           10 \
    --init_agent_energy     50 \
    --init_food             70 \
    --food_zones            4 \
    --food_spawn_rate       1 \
    --food_mechanism \
    --vision_radius         3 \
    --dead_agent_food       "single" \
    --artifact_creation \
    --artifact_creation_cost 0 \
    --no-inert_artifacts \
    --no-reproduction_allowed \
    --agent_lifespan        300 \
    \
    `# Run` \
    --max_parallel_workers  8 \
    --save_video
