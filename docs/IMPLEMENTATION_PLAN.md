# Implementation Plan — Draft, Not Approved

## Phase 0 — Repository and dataset verification
- Inspect current workspace without Git commands.
- Verify supplied data files, schemas, counts, JSON/CSV consistency, IDs, references, nulls, and edge cases.
- Record discrepancies and questions.
- No application code changes.

## Phase 1 — Architecture and contracts
- Finalize stack and monorepo layout.
- Define database entities and ownership constraints.
- Define REST contracts and exact MCP input/output schemas.
- Define auth/token behavior and eval token contract.
- Define deterministic diet/allergen/price/confirmation rules.
- No implementation until user approves.

## Phase 2 — Foundation and data import
- Set up backend/frontend skeleton and local configuration.
- Define schema/migrations.
- Implement safe, repeatable dataset import preserving IDs.
- Add seed validation tests.

## Phase 3 — Authentication and profiles
- Signup/login and user profile.
- Eval token endpoint with exact contract.
- Bearer authentication and per-user isolation tests.

## Phase 4 — Commerce domain and REST API
- Restaurant search and filters.
- Menu retrieval.
- Cart operations.
- ETA calculation using approved origin fallback/address strategy.
- Closed restaurant enforcement.

## Phase 5 — Orders and confirmation safety
- Preview/confirmation records.
- Cart snapshot/version binding, expiry, single-use semantics.
- Place, track, cancel, and lifecycle simulator.
- Negative tests for replay, stale cart, wrong user, expiry, closed restaurant.

## Phase 6 — MCP server
- Implement eight typed tools using shared application services.
- Bearer auth per user.
- Streamable HTTP `/mcp` endpoint.
- Verify with MCP Inspector and at least one named MCP client.

## Phase 7 — Guardrails and Genie agent
- Deterministic diet/allergen/price/open-state validation.
- Prompt-injection-resistant handling of catalogue data.
- Multi-turn cart edits and clarification behavior.
- Mandatory preview and explicit user confirmation before ordering.

## Phase 8 — Web interface
- Chat UI, streaming replies, visible tool trace, live cart panel.
- Error and clarification states.

## Phase 9 — Evaluation and hardening
- Run at least 25 distinct intent records end-to-end (prefer all 40).
- Report success, constraint violations, average tool calls, latency, and cost.
- Add adversarial/hidden-test-style cases.
- Document actual failures and fixes; never fabricate results.

## Phase 10 — Deployment and handoff
- Verify free-tier suitability and external MCP reachability.
- Deploy only with user approval.
- Write README, architecture, test-token instructions, MCP client setup, and actual eval results.
- User handles all Git/repository/publication actions.

