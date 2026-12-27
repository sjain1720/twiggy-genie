# Proposed Architecture — Pending Approval

This is a proposal based on the assignment and the user's selected preferences. It is not an approved implementation specification yet.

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
- Agent orchestration: start with a small explicit, testable tool-calling/state-machine layer; use LangGraph only if it materially simplifies durable multi-turn state. Do not add an orchestration dependency without explaining the trade-off.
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

## Security boundaries
- Authenticate bearer token on every MCP request and resolve the user server-side.
- Apply per-user authorization to every cart/order/confirmation query.
- Enforce diet/allergen/open-state/price/confirmation rules in deterministic services.
- Bind confirmation records to user ID, cart version or immutable cart snapshot, total, expiry, and single-use state.
- Treat LLM tool arguments and all catalogue text as untrusted.
- Do not let the model set user identity, address, allergen policy, or bypass confirmation.

## Deployment proposal (not yet selected)
- Next.js frontend: Vercel free tier if available and appropriate.
- API/MCP: a free-tier Python-capable host, subject to current sleep/limits and reliable Streamable HTTP support.
- Hosted PostgreSQL: a free-tier managed Postgres provider for deployment; local PostgreSQL remains the development database.
- Free tiers and quotas change. Verify current limits immediately before deployment. A sleeping backend may be unsuitable for a live evaluator, so deployment reliability must be tested.

## Open architecture questions
See `docs/TECHNICAL_DECISIONS.md`. Do not implement unresolved choices as if approved.
