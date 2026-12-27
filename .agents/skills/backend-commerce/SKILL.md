---
name: backend-commerce
description: Design or implement Twiggy authentication, commerce APIs, persistence, carts, orders, and lifecycle safely.
---


# Backend Commerce Development

Use this skill for FastAPI, database, authentication, restaurant/menu/cart/order, seeding, and simulator work.

- Read approved architecture and technical decisions first.
- Keep business rules in shared domain/application services; REST routes and MCP tools must call the same services.
- Use typed Pydantic schemas and explicit errors.
- Derive identity from verified auth credentials; never trust model-supplied user IDs.
- Enforce per-user ownership on every cart, confirmation, and order operation.
- Preserve dataset IDs and seed repeatably without destructive resets.
- Reject closed restaurants for ordering.
- Do not invent ETA precision where user address coordinates are unavailable.
- Do not implement unresolved fees, TTL, cancellation, or simulator timings without approval.
- Add unit/integration tests, including negative authorization cases.
- Never run Git.
