#!/bin/bash
# Phase 1 baseline (no-role) run for the role-discovery research line.
#
# Same model and population size as the forced run, but role_assignment
# is "none" (default) and reproduction is enabled — beings live their
# normal lifespan and the cohort turns over. This is the actual
# research condition; the forced run is calibration.
#
# See CONTEXT.md and docs/adr/0002-forced-run-regime.md for why
# forced and baseline are deliberately different ecological regimes.
#
# Usage: bash role_experiments/run_baseline.sh <seed_index>
#   e.g.  bash role_experiments/run_baseline.sh 0

set -euo pipefail

# Activate the conda env so the env's bin/ (which provides ffmpeg used
# by the post-run video stitch) is on PATH for the python subprocess.
# Override CONDA_BASE if your conda lives elsewhere.
CONDA_BASE="${CONDA_BASE:-/Users/patrick/miniforge3}"
CONDA_ENV="${CONDA_ENV:-terralinguia}"
# shellcheck source=/dev/null
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "${CONDA_ENV}"

SEED_IDX="${1:-0}"
EXP_NAME="phase1_baseline_seed${SEED_IDX}"

python main.py \
    `# Experiment` \
    --exp_name              "${EXP_NAME}" \
    --exp_description       "Phase 1 baseline (no role) run, seed ${SEED_IDX}" \
    --max_ts                1000 \
    \
    `# Agent LLM (local vLLM)` \
    --model                 "QWEN3.6A3" \
    --ports                 9000 9001 9002 9003 9010 9011 9012 \
    \
    `# No forced roles — baseline observes organic emergence (Q11/C)` \
    --role_assignment       "none" \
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
    `# Environment — default reproductive regime` \
    --grid_size             50 \
    --init_agents           10 \
    --init_agent_energy     50 \
    --init_food             100 \
    --food_zones            1 \
    --food_mechanism \
    --vision_radius         6 \
    --dead_agent_food       "single" \
    --artifact_creation \
    --artifact_creation_cost 0 \
    --no-inert_artifacts \
    --reproduction_allowed \
    --reproduction_cost     50 \
    --agent_lifespan        100 \
    \
    `# Run` \
    --max_parallel_workers  8 \
    --save_video
