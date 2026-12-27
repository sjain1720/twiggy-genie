# Approved Architecture — Milestone 1

This records the approved Phase 1 architecture and decisions. Application implementation remains subject to approval of each subsequent milestone.

## User-selected constraints
- Development environment: VS Code with the Codex extension.
- Database during development: local PostgreSQL.
- LLM preference: Gemini API.
- Deployment preference: free-tier services where practical.

## Proposed stack
- Web: Next.js + TypeScript.
- Backend/API: Python + FastAPI + Pydantic.
- Persistence: PostgreSQL + SQLAlchemy + Alembic.
- MCP: official Python MCP SDK, Streamable HTTP transport, mounted/exposed at `/mcp`.
- Agent orchestration: direct Gemini tool calling with backend validation; no orchestration framework.
- LLM: Gemini API through a provider adapter; model name and key configured via environment variables, not hard-coded.
- Streaming: SSE for Genie responses/tool events unless a demonstrated requirement favors WebSockets.
- Tests: Pytest for backend/MCP/agent integration; frontend tests as needed.

## Proposed monorepo layout
```text
twiggy-genie/
  AGENTS.md
  .agents/skills/
  docs/
  dataset/                 # original supplied files, unchanged
  apps/
    web/                   # Next.js UI
    api/                   # FastAPI, commerce domain, MCP endpoint, agent service
  tests/
  scripts/                 # seed, eval, local utilities
  .env.example
  README.md
```

Keep commerce business rules in a domain/service layer. REST routes, MCP tools, and Genie should call the same application services; do not duplicate cart/order/safety logic across transports.

The Genie backend endpoint uses direct Gemini function calls from the existing MCP tool schemas. Model-proposed calls pass through the same shared MCP-to-service adapter used by the MCP server. The model cannot place orders in its tool loop; the authenticated Genie endpoint owns a hash-only confirmation state and requires affirmative user turns before calling the shared placement service. The Next.js interface proxies API calls server-side to `API_SERVER_ORIGIN` and displays conversation tool traces and cart state. Its SSE adapter streams tool events and completed reply text in chunks after the agent turn; Gemini token-level streaming is not implemented.

## Security boundaries
- Authenticate bearer token on every MCP request and resolve the user server-side.
- Apply per-user authorization to every cart/order/confirmation query.
- Enforce diet/allergen/open-state/price/confirmation rules in deterministic services.
- Bind confirmation records to user ID, cart version or immutable cart snapshot, total, expiry, and single-use state.
- Treat LLM tool arguments and all catalogue text as untrusted.
- Do not let the model set user identity, address, allergen policy, or bypass confirmation.

## Approved domain decisions

- Diet rules: veg allows `veg`; eggetarian allows `veg` and `egg`; nonveg allows all dataset veg types; Jain requires `veg` and `jain_friendly=true`.
- Allergy filtering uses only declared dataset tags. For an allergy profile, an empty/unknown tag array excludes the dish. Passing the declared-tag check is not an allergen-free or cross-contamination guarantee.
- Budget and the extra confirmation threshold use cart subtotal; fees and taxes are omitted because no source specifies them. Backend applies the profile ceiling and any lower request-specific `max_total` supplied to preview.
- City-only ETA uses a synthetic origin computed as the centroid of restaurant coordinates in that city from the source dataset, and a configurable 20 km/h travel-speed assumption. Label it as a city-level estimate. Do not geocode or invent address data.
- Confirmation TTL defaults to 10 minutes and is configurable. Cart changes invalidate outstanding confirmations. IDs are opaque, stored as hashes, bound to owner and exact cart snapshot, expire, and are consumed once.
- Above ₹2,000, the first preview creates only a high-value confirmation challenge. A second preview call with that challenge occurs after the user's second explicit acknowledgement and yields the placeable confirmation ID. Backend enforces both steps for REST, Genie, and MCP.
- Order state progression is computed from persisted `placed_at` plus a configurable stage interval (default 60 seconds per transition), then persisted when observed. This survives process restarts without in-memory timers. Cancellation is accepted only in `PLACED`.

## API and MCP contract

The endpoint/tool schemas and minimal REST paths are recorded in `docs/TECHNICAL_DECISIONS.md`. All transports call the same service functions. The MCP adapter contains protocol/auth adaptation only; it does not implement independent commerce or safety rules.

## Deployment

Deployment and hosting configuration are out of implementation scope. The user's free-tier preference remains a later deployment consideration; do not add provider-specific configuration during the required milestones.

## Decision record

Approved technical defaults and public contracts are in `docs/TECHNICAL_DECISIONS.md`.
