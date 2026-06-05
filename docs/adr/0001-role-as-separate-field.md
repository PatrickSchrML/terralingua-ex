---
status: accepted
---

# Role is a separate field on `LLMAgent`, not an `exogenous_motivation` value

For the role-discovery research line we need to inject role-specific instructions per being. The existing `exogenous_motivation` field stores a key string (`"base"`, `"creative"`, `"none"`) that is resolved to text at prompt-build time via the `MOTIVATIONS` dict, then checkpointed and restored as a key.

We considered (A) merging role names into `MOTIVATIONS`, (B) detecting key-vs-text inside `LLMAgent`, and (C) adding a separate `role_motivation` (or similarly named) field. We chose **C** because role assignment is conceptually independent of the global motivation preset, the experimental design holds `exogenous_motivation` at `base`, and overloading the existing field would entangle two orthogonal mechanisms in checkpoints, logs, and validation. Option C makes role state explicit in `get_state_ckpt`, in agent JSONL logs, and in the prompt template.

## Consequences

- `LLMAgent.__init__` gains a `role` (or similar) parameter; it is checkpointed and restored separately.
- `prompt_templates.py` renders both `{{ exogenous_motivation }}` and `{{ role_motivation }}` in the system prompt; role text appears below or replaces the motivation block (to be decided at implementation time).
- Offspring and respawn paths must propagate `role` independently from `exogenous_motivation`.
