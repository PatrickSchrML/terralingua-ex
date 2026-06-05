# TerraLingua

A multi-agent simulation in which LLM-driven **beings** live, act, and communicate in a 2D grid world. The current research focus is whether **roles** emerge organically among beings, and how to detect and characterise them.

## Language

**Being**:
An autonomous LLM-driven entity inhabiting the grid world. Has energy, a lifespan, a position, an inventory, and a genome. Each step it observes its surroundings and chooses one action.
_Avoid_: Agent (used in code as `LLMAgent`, but in domain conversation prefer "being").

**Role**:
A pattern of behaviour and self/other-recognition that distinguishes one being from others in its community (e.g. Forager, Explorer, Trader, Builder, Communicator). A role can be **forced** (injected via prompt for experimental control) or **emergent** (arising spontaneously from agent decisions).
_Avoid_: Job, class, type.

**Exogenous Motivation**:
A baseline prompt fragment shared by all beings that frames how they should approach the world (e.g. `base`, `creative`, `none`). Held constant at `base` for role experiments — role injection is a separate mechanism, not a motivation preset.
_Avoid_: Mixing with **Role**.

**Forced Role**:
A role assigned at initialisation by injecting role-specific instructions into the being's system prompt. Used in Phase 1 to validate that role differentiation is measurable when ground-truth is known. The five forced roles are crisp and chosen so each pins to a distinguishable primary metric:

  - **Forager** — move toward food; eat; hoard (does not give energy away). Signal in food intake.
  - **Explorer** — move toward unvisited cells; signal in spatial novelty.
  - **Builder** — accumulate and manipulate artifacts; signal in `create_artifact` + `pickup_artifact` frequency.
  - **Communicator** — distribute information; signal in additive message rate + artifact distribution ratio.
  - **Provider** — collects its own food *and* shares surplus with non-foragers (Builders, Communicators, Explorers). Subsumes the retired Donor role (see ADR-0003). Signal in `food_intake * give_freq`.

The earlier Donor role (a "pure conduit" that took from Foragers and redistributed to others without eating) was merged into Provider on 2026-05-21 because under self-preservation pressure Donors became indistinguishable from Providers — both ate food and shared surplus.

**Emergent Role**:
A role a being adopts without prompt-level instruction. The central object of study.

**Behavioural Fingerprint**:
A multi-component descriptor of a being's behaviour over a time window, used to cluster beings into roles post-hoc. Components: availability-normalised action frequencies, message rate, artifact distribution ratio (give+drop / create+pickup), spatial novelty (unique cells / moves), and energy intake.

**Causal Influence**:
The degree to which a being's outputs (messages, given/dropped artifacts) change the subsequent behaviour of observers. A relational property of the social graph rather than of any single being's action mix; the primary signal of the Communicator role beyond its own distribution-oriented action ratio.

## Relationships

- A **Being** has at most one **Role** at a time. A role can change over the being's lifetime.
- A **Forced Role** is set on initial beings only. **Offspring and respawned beings have no forced role** — they start as role-less ("none") beings whether or not their parent had one. This decouples role from lineage and from genome so that any observed parent-child similarity in Phase 2b can be attributed to genome inheritance or social learning, not to a shared role prompt. (Note: "role-less" here means role "none"; do not confuse with the **free condition** below, where beings actively self-assign roles.)
- **Role**, **Exogenous Motivation**, and **Genome** are three orthogonal axes:
  - **Role**: set at init for some beings (forced experiments) or never (baseline). Not inherited.
  - **Exogenous Motivation**: held constant at `base` across the whole role-research line.
  - **Genome**: random at the initial population; offspring inherit a mutated copy of their parent's genome (existing mechanism, unchanged).

## Experimental conditions

Three conditions differ only in the `role_assignment` setting; the environment is held identical so the comparison is apples-to-apples.

- **baseline** (`none`): no roles. Open-ended motivation. The control.
- **forced** (`forced_uniform`): initial beings round-robin-assigned to the 5 roles for life.
- **free** (`free`): beings see the full role menu and **self-assign**, switching any turn (per-step `role` field) with a periodic reflection nudge (`role_reprompt_interval`, default 25 steps). This is the adaptive condition.

The headline question is which condition best sustains the community, measured by **mean longevity** (see `analysis_scripts/community_metrics.py`). First result (ADR-0004): free > baseline > forced — but free wins by beings collapsing to Forager, not by adaptive specialisation.

## Flagged ambiguities

- "Role" vs. "Exogenous Motivation": resolved — distinct concepts with separate fields on the being. Exogenous motivation stays at `base` for role experiments.
- "role-less" (role "none", e.g. offspring) vs. the "free" condition (beings self-assign roles): resolved — distinct. See Relationships and Experimental conditions above.

## Operational notes

- **Model strategy**: All exploratory and primary experiments run on locally-served open models via vLLM (e.g. Qwen 3.6, DeepSeek V4-Flash) on the DFKI Pegasus cluster. Headline runs on `claude-sonnet-4-6` and OpenAI models are scheduled only after local results justify them.

- **Analysis-pipeline migration**: The analysis scripts in `analysis_scripts/` are being migrated from the closed Anthropic/OpenAI defaults to vLLM. Status:
  - `001_llm_agent_analyser.py` — vLLM support complete.
  - `003_llm_group_analyser.py` — to migrate (Week 1–2). The chunking logic gets a fresh review as part of the migration; the prior `003_llm_group_analyser_contextfix.py` exploration is abandoned and can be deleted.
  - `004_artifact_analysis.py`, `005_artifact_classification.py`, `006_artifact_philogeny.py` — deferred until artifact-centric analyses become a research priority.
  - **Embeddings** (used by `artifact_complexity.py` and 006): supported via either local sentence-transformers (e.g. `BAAI/bge-large-en-v1.5`) or vLLM-served embedding models (e.g. `Qwen/Qwen3-Embedding-8B`). OpenAI embeddings are not used in the role-research line; existing OpenAI-derived caches like `vectorizer.joblib` are not assumed valid.

- **Analyser validation**: The migrated local-LLM analyser (001 + 003) is validated by two complementary procedures before being used to draw research conclusions:
  1. **Cross-model agreement on canonical data** — run the migrated analyser on the original authors' [GPaolo/TerraLingua HuggingFace dataset](https://huggingface.co/datasets/GPaolo/TerraLingua) and measure agreement (tag overlap, classification overlap) with the published Sonnet/Haiku annotations the authors used. Picks a local model whose output is "close enough" to the canonical analyser.
  2. **Forced-role classification benchmark** — once Phase 1 forced runs are in, feed unlabelled forced-being logs to the analyser and check whether it recovers the assigned role from behaviour, memory, and artifacts alone. Uses the assigned `role_list` labels as ground truth. Independent of Sonnet's reliability; tests the analyser's ability to detect roles from behaviour.
