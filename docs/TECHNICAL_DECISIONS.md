# Technical Decisions and Open Questions

## Confirmed by user
| Topic | Choice |
|---|---|
| Coding environment | VS Code + Codex extension |
| Development database | Local PostgreSQL |
| Preferred LLM | Gemini API |
| Deployment budget | Prefer free tier |
| Git operations | User only; Codex must not execute any Git command |

## Proposed, awaiting approval
| Topic | Proposal | Why / caveat |
|---|---|---|
| Frontend | Next.js + TypeScript | Single web app with streaming UI |
| Backend | FastAPI + Pydantic | Typed REST and shared service layer |
| ORM/migrations | SQLAlchemy + Alembic | Relational model and controlled schema changes |
| MCP SDK | Official Python SDK | Required Streamable HTTP MCP server |
| Agent | Small explicit tool-calling workflow first | Avoid framework overhead; introduce LangGraph only if justified |
| Streaming | SSE | Adequate for streamed assistant/tool events and status updates |
| Deployment | Vercel + free API host + hosted free Postgres | Verify quotas, sleep behavior, and MCP connectivity before relying on it |

## Questions to resolve before implementation
1. Does the evaluator require only the stated token endpoint, or should full signup/login UI and flows also be implemented? The brief says both; likely implement both.
2. Should `eggetarian` allow egg dishes but exclude meat/seafood? The token contract includes it; M1 does not define it.
3. For eval users with city but no address/coordinates, what deterministic ETA origin should be used? Proposal: a documented city-center reference coordinate, explicitly labeled as a fallback, while normal user profiles store delivery address/coordinates.
4. Should budget and request constraints apply to subtotal only or include any delivery fee/tax? No fee/tax fields are in the dataset/brief.
5. What confirmation TTL should be used, and should confirmation be invalidated on any cart change? Proposal: short configurable TTL and invalidate on every cart mutation.
6. What are the order simulator transition intervals and cancellation cutoff? The brief defines states but not timing/cancellation rules.
7. Does `cancel_order` cancel only before a particular state? The brief does not specify.
8. Is a Gemini API key already available, and which Gemini model/quota is accessible to this account? Free availability/limits can change; keep model configurable.
9. Is Docker available for local PostgreSQL, or is PostgreSQL already installed locally? Do not assume Docker.

## Decision log
No implementation decisions have been approved yet beyond the user's selected environment/preferences above.
