# Implementation Plan — Approved Scope, Phase 1 Complete

## Phase 0 — Repository and dataset verification
- Inspect current workspace without Git commands.
- Verify supplied data files, schemas, counts, JSON/CSV consistency, IDs, references, nulls, and edge cases.
- Record discrepancies and questions.
- No application code changes.

## Phase 1 — Architecture and contracts (complete)
- Finalize stack and monorepo layout.
- Define database entities and ownership constraints.
- Define REST contracts and exact MCP input/output schemas.
- Define auth/token behavior and eval token contract.
- Define deterministic diet/allergen/price/confirmation rules.
- Incorporate durable order simulation and shared-service requirements.
- Acceptance: approved stack; endpoint and eight tool contracts recorded; auth, ownership, diet/allergen, ETA, subtotal, confirmation, lifecycle, and cancellation defaults documented.
- Result: complete in documentation. No application code changed. Contract review/readback performed; no automated test suite exists yet, so no tests were run in this milestone.

## Phase 2 — Foundation and data import (complete)
- Set up backend/frontend skeleton and local configuration.
- Define schema/migrations.
- Implement safe, repeatable dataset import preserving IDs.
- Add seed validation tests.
- Acceptance: app skeletons build; migration creates the approved schema; full dataset validates; importer is idempotent, inserts missing rows, and rejects conflicting IDs without overwriting or deleting.
- Result: complete. `uv run pytest -q` passed; frontend typecheck and production build passed; migration was exercised against ephemeral SQLite and rendered as PostgreSQL SQL offline. No persistent database was migrated or seeded.

## Phase 3 — Authentication and profiles (complete)
- Signup/login and user profile.
- Eval token endpoint with exact contract.
- Bearer authentication and per-user isolation tests.
- Acceptance: eval token returns only a bearer token and authenticates profile requests; signup requires email, password, and address-bearing profile; login returns a new bearer token; user profile changes remain isolated.
- Result: complete. 23 backend tests passed, including invalid auth, eval-token shape, signup/login, profile validation, and two-user isolation. No PostgreSQL database was used.

## Phase 4 — Commerce domain and REST API (complete)
- Restaurant search and filters.
- Menu retrieval.
- Cart operations.
- ETA calculation using approved origin fallback/address strategy.
- Closed restaurant enforcement.
- Acceptance: typed service/API tests cover filters, menu IDs, cart ownership, closed restaurant rejection, and approved ETA fallback behavior.
- Result: complete. Commerce behavior is in shared services, with authenticated REST adapters. 32 backend tests pass across phases 2–4. ETA uses the approved dataset-derived city origin; no PostgreSQL state was changed.

## Phase 5 — Orders and confirmation safety (complete)
- Preview/confirmation records.
- Cart snapshot/version binding, expiry, single-use semantics.
- Place, track, cancel, and lifecycle simulator.
- Negative tests for replay, stale cart, wrong user, expiry, closed restaurant.
- Acceptance: only a current, unexpired, unused, same-user confirmation for the exact cart snapshot can place an order; lifecycle and cancellation follow approved rules.
- Result: complete. Backend enforces low- and high-value confirmation flows, clears the cart after placement, and calculates/persists lifecycle progress from `placed_at`. 41 backend tests pass across Phases 2–5. Migration chain applied to ephemeral SQLite; no PostgreSQL database was changed.

## Phase 6 — MCP server
- Implement eight typed tools using shared application services.
- Bearer auth per user.
- Streamable HTTP `/mcp` endpoint.
- Verify with MCP Inspector and at least one named MCP client.
- Acceptance: MCP exposes exactly the eight required tool names; each request requires a valid bearer token; calls use the same authenticated user and service validations as REST; local Streamable HTTP client can exercise discovery, menu, cart, preview, placement, tracking, and cancellation.
- Result: complete. Official Python MCP SDK 2.4.1 serves `/mcp` with typed input/output schemas and a per-request bearer-auth wrapper; all tools delegate to the existing commerce/order services. The official SDK Streamable HTTP client exercised all eight tools against the ASGI app; missing/invalid bearer tokens were rejected. `uv run pytest -q` passed 43 tests total. No MCP Inspector run or external hosted-client verification was performed.

## Phase 7 — Guardrails and Genie agent
- Deterministic diet/allergen/price/open-state validation.
- Prompt-injection-resistant handling of catalogue data.
- Multi-turn cart edits and clarification behavior.
- Mandatory preview and explicit user confirmation before ordering.
- Acceptance: authenticated Genie calls use the same eight tool definitions and shared services as MCP; invalid model arguments are revalidated; model output cannot place an order; low-value placement requires a later explicit affirmative turn; high-value placement requires two distinct affirmations and a second preview; conversation state is user-scoped and confirmation IDs remain hash-stored; allergen-safe claims are rejected deterministically.
- Result: implemented and verified against the existing MCP tool surface. Added `POST /api/genie/chat` with direct Gemini function calling, user-owned conversation confirmation state, shared MCP tool dispatch, bounded tool iterations, explicit confirmation handling, and deterministic allergen/order-claim protection. Multi-turn additions and re-preview are covered. The required tool set has no remove/decrement operation, so Genie cannot remove a dish or reduce its quantity without a contract change. Tests use a fake Gemini client; no API key was configured and no live Gemini request was made. `uv run pytest -q` passed 48 tests. The new migration was applied to ephemeral in-memory SQLite; no persistent database was migrated.

## Phase 8 — Web interface
- Chat UI, streaming replies, visible tool trace, live cart panel.
- Error and clarification states.
- Acceptance: users can sign up/sign in with profile data, send multi-turn Genie requests, view tool calls and preview contents, explicitly confirm both confirmation steps, see the authenticated cart update, and recover from API/provider errors. Replies and tool events are delivered through an SSE response.
- Result: web UI implemented with account access, chat, confirmation actions, visible tool-call events, live cart polling, and error states. `POST /api/genie/chat/stream` emits status, tool-call, text-delta, and complete SSE events; the page consumes the stream and updates the reply as text chunks arrive. Gemini generation completes before text deltas are emitted, so provider token-by-token streaming is not implemented. Production build and typecheck pass; backend suite passes 49 tests.

## Phase 9 — Evaluation and hardening
- Run at least 25 separate supplied intent records end-to-end (prefer all 40; retain repeated request text with different profiles).
- Report success, constraint violations, average tool calls, latency, and cost.
- Add adversarial/hidden-test-style cases.
- Document actual failures and fixes; never fabricate results.
- Acceptance: run at least 25 separate supplied intent records end-to-end and record measured metrics; adversarial cases cover diet/allergen restrictions and unsafe ordering; README contains actual results.
- Result: evaluator implemented at `apps/api/src/twiggy_genie/evaluation.py`; it preserves all 40 supplied records, uses isolated in-memory SQLite, and reports per-intent checks, tool calls, latency, and available token/cost data. Added tests for every supported allergen tag, unknown allergen data, diet combinations, expectation scoring, and metric aggregation. `uv run pytest -q` passed 68 tests. The evaluator was run, but live evaluation is **blocked**: `GEMINI_API_KEY` is absent, so 0/40 intents completed and all live metrics are unavailable. README records the exact result. Phase 9 acceptance is not complete until at least 25 real intent records run successfully through Genie.

## Phase 10 — Deployment and handoff
- Verify free-tier suitability and external MCP reachability.
- Deploy only with user approval.
- Write README, architecture, test-token instructions, MCP client setup, and actual eval results.
- User handles all Git/repository/publication actions.

## Current status

Phases 1–8 are implemented. Phase 9 evaluation tooling and hardening tests are implemented, but the live evaluation acceptance criterion remains blocked pending a configured Gemini API key. Provider token-by-token streaming remains outstanding.

