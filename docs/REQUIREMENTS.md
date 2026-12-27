# Twiggy Genie — Requirements Baseline

## Source of truth
This document summarizes the user-provided assignment brief. The full brief remains authoritative.

## Deliverables
1. Twiggy Commerce API: restaurants, menus, carts, orders, seeded dataset, and order-status simulator.
2. Twiggy MCP server: remote Streamable HTTP at `/mcp`, bearer-authenticated per user, exposing the required tools.
3. Genie web app: natural-language multi-turn ordering using the same MCP tools, streaming replies, visible tool calls, and live cart panel.

## Required public contract
- `POST /api/eval/token`
- Request profile shape: `{"diet":"veg"|"jain"|"eggetarian"|"nonveg","allergens":[...],"city":"...","budget":500}`. Phase 1 contract requires all four fields, including numeric budget.
- Create a fresh user with that profile and return `{"token":"..."}`.
- Returned token must work as the MCP bearer token.
- Preserve required MCP tool names exactly: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- `place_order` must reject missing, invalid, expired, replayed, wrong-user, or stale-cart confirmation IDs.

## Mandatory requirements
- M1: signup/login; profile includes address, diet, allergens, default budget; every cart/order belongs to one user.
- M2: search filters for cuisine, vegetarian status, price, rating; ETA = prep time + distance-based travel; menus, carts, order lifecycle `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`; closed restaurants cannot accept orders.
- M3: typed MCP inputs/outputs, per-user bearer auth, external MCP-client compatibility, server-enforced preview/confirmation requirement.
- M4: natural-language Genie ordering over the same MCP tools; multi-turn edits; one clarifying question when needed; always show cart preview and wait for affirmative confirmation.
- M5: deterministic code guardrails for allergens, diet, additional confirmation above ₹2,000, and prompt injection in restaurant data.
- M6: reproducible end-to-end evaluation for at least 25 sample intents; report task success, constraint violations, average tool calls, latency, and cost. README must contain actual results.

## Good-to-have
- G1 streaming and readable tool-call trace.
- G2 preference memory from past orders.
- G3 live order tracking pushed into chat via SSE or WebSocket.

## Evaluation priorities
MCP server (20), agent quality (20), commerce API (15), guardrails (15), auth/data model (10), evals (10), engineering/deployment/docs (10), bonus up to +30.

## Approved implementation decisions for unspecified behavior

- Eggetarian means dataset `veg` and `egg`, excluding `nonveg`. Jain means dataset `veg` plus `jain_friendly=true`; no ingredient-level inference.
- For an allergy profile, exclude dishes with empty/unknown allergen tags and exclude any dish whose declared tags intersect the profile. Do not claim guaranteed allergen-free preparation or no cross-contamination.
- Budgets and the additional confirmation above ₹2,000 apply to cart subtotal. No fee or tax is added.
- The authenticated profile budget is always enforced. A lower request-specific `max_total` is passed to preview and enforced by the backend; it cannot raise the profile budget.
- City-only ETA uses a derived city centroid from the supplied restaurant coordinates as a synthetic origin, plus a configurable 20 km/h travel-speed assumption; label it as an estimate, never as the user's actual address.
- Confirmation TTL defaults to 10 minutes and is configurable. Every cart mutation invalidates prior confirmations. Confirmations are owner-bound, snapshot-bound, expiring, single-use records.
- Above ₹2,000 requires two distinct user acknowledgements. The first preview creates a challenge; a second preview call after affirmative acknowledgement exchanges it for the placeable confirmation. Backend enforces this for all transports.
- Order states progress in the required order using persisted order timestamps and configurable 60-second default intervals per transition. State is recalculated after restart. Cancellation is allowed only in `PLACED`.
- Signup/login, profile management, and the eval-token endpoint are in scope. OAuth, social login, admin roles, preference memory, and deployment configuration are out of scope.
- Spice values are preserved as supplied, including 0. No source records or IDs are rewritten.

These are implementation defaults for requirements that lack detailed behavior, not additional assignment requirements. Their values are documented in `docs/TECHNICAL_DECISIONS.md`.

