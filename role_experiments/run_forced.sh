#!/bin/bash
# Phase 1 forced-role run for the role-discovery research line.
#
# Design constants come from:
#   docs/adr/0001-role-as-separate-field.md
#   docs/adr/0002-forced-run-regime.md
#   docs/adr/0003-phase1-go-no-go-criterion.md
#
# Fixed cohort (no reproduction, lifespan == max_ts) so the 10 forced
# beings live the entire run and Phase 2a metrics get clean per-role
# samples for the full duration. Round-robin over 5 roles gives 2
# beings per role — the minimum useful per-role sample.
# (Donor merged into Provider on 2026-05-21; see ADR-0003.)
#
# Local model via vLLM. Expects vLLM serving Qwen/Qwen3.6-35B-A3B on
# at least one of the ports listed below. The router probes
# http://127.0.0.1:<port>/v1/models to discover live instances.
#
# Usage: bash role_experiments/run_forced.sh <seed_index>
#   e.g.  bash role_experiments/run_forced.sh 0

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
EXP_NAME="phase1_forced_seed${SEED_IDX}"

python main.py \
    `# Experiment` \
    --exp_name              "${EXP_NAME}" \
    --exp_description       "Phase 1 forced-role calibration run, seed ${SEED_IDX}" \
    --max_ts                300 \
    \
    `# Agent LLM (local vLLM)` \
    --model                 "QWEN3.6A3" \
    --ports                 9000 9001 9002 9003 9010 9011 9012 \
    \
    `# Roles (forced_uniform: round-robin assignment to the 20 initial beings)` \
    --role_assignment       "forced_uniform" \
    --role_list             forager explorer builder communicator provider \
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
    `# Environment — fixed cohort regime per ADR-0002` \
    --grid_size             35 \
    --init_agents           10 \
    --init_agent_energy     50 \
    `# Food economy: more initial food for warmup buffer; 4 zones keep` \
    `# food spatially dispersed so Explorer beings see genuine novelty.` \
    `# food_zones=2 clustered food too tightly — Explorer failed to` \
    `# differentiate. Low spawn rate (1) keeps food scarce after warmup.` \
    --init_food             70 \
    --food_zones            4 \
    --food_spawn_rate       1 \
    --food_mechanism \
    `# Information-hard regime: small vision + large grid make food hard to` \
    `# FIND (not just scarce), so scouting/communication/redistribution pay` \
    `# off. Tests whether roles beat baseline when foraging alone is weak.` \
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
