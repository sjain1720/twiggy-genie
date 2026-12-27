# Codex First Prompt — Analysis Only

Read `AGENTS.md` and every relevant document under `docs/` before doing anything. Follow the no-Git rule strictly.

The user has selected: VS Code + Codex extension, local PostgreSQL for development, Gemini API preference, and free-tier deployment preference.

The original assignment is Twiggy Genie. The provided source dataset is expected under `dataset/` and contains `README.md`, `restaurants.json/.csv`, `dishes.json/.csv`, and `intents.json`. Do not modify these source files.

## Current task: analysis only
Do not create, edit, delete, rename, move, install, migrate, seed, deploy, or run any Git command. Do not execute Git directly or indirectly. Do not start implementation.

1. Inspect the workspace structure and determine whether dataset files are present. Do not inspect `.git` or run Git commands.
2. Read the original dataset README and inspect all dataset files. Verify JSON/CSV row counts and consistency, exact schemas, nulls, ID uniqueness, foreign keys, enum values, numeric ranges, and intent coverage.
3. Compare actual data with `docs/DATASET_ANALYSIS.md`; report corrections rather than blindly trusting the summary.
4. Review `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/TECHNICAL_DECISIONS.md`, and `docs/IMPLEMENTATION_PLAN.md` against the assignment brief.
5. Identify contradictions, missing information, and hidden-test risks. Pay special attention to `eggetarian`, Jain semantics, spice level zero, allergen guarantees, ETA when eval-token profiles have no address, budget/fees, confirmation TTL/replay/cart mutation, cancellation rules, and order simulator timing.
6. Recommend the smallest coherent architecture that satisfies the exact contract. Validate current official SDK/API compatibility before recommending dependencies; do not install anything.
7. Provide a phased implementation plan with acceptance criteria and test cases for each phase.
8. Ask one consolidated list of decisions/questions that genuinely block implementation. Separate mandatory decisions from optional preferences.

## Output format
- Workspace inventory (without Git information)
- Dataset verification table and discrepancies
- Requirements traceability matrix (requirement → component → proposed test)
- Proposed architecture and reasons
- Security/threat model for auth, user isolation, prompt injection, allergens, diet, cart ownership, and confirmation IDs
- Phase plan with measurable acceptance criteria
- Questions requiring user decisions

Stop after the report. Wait for explicit user approval before making any changes.
