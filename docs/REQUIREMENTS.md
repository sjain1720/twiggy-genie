# Twiggy Genie — Requirements Baseline

## Source of truth
This document summarizes the user-provided assignment brief. The full brief remains authoritative.

## Deliverables
1. Twiggy Commerce API: restaurants, menus, carts, orders, seeded dataset, and order-status simulator.
2. Twiggy MCP server: remote Streamable HTTP at `/mcp`, bearer-authenticated per user, exposing the required tools.
3. Genie web app: natural-language multi-turn ordering using the same MCP tools, streaming replies, visible tool calls, and live cart panel.

## Required public contract
- `POST /api/eval/token`
- Request profile shape: `{"diet":"veg"|"jain"|"eggetarian"|"nonveg","allergens":[...],"city":"...","budget":500}` (budget shown as a number; confirm optionality/default behavior from the evaluator contract before implementation).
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

## Decisions that must not be silently assumed
- The token contract lists `eggetarian`, while M1 describes veg/non-veg/Jain. Support the explicit token enum unless the evaluator clarifies otherwise; define eggetarian semantics explicitly (likely veg + egg allowed, nonveg excluded) and ask user to approve.
- The dataset README says spice level 1–5, but observed records include 0. Preserve raw values; decide display/filter semantics explicitly.
- Eval token profile example supplies city but no address coordinates, while ETA requires distance to the user's address. Decide a documented deterministic city reference location or another evaluator-compatible fallback; do not claim it is a real delivery address.
- The brief does not specify delivery fees, taxes, cancellation windows, simulator transition intervals, or confirmation TTL. Ask before fixing these values.
- `jain_friendly` is the available dataset flag; the dataset does not provide a complete ingredient list. Do not infer ingredient-level Jain compliance beyond explicit data.
- Allergen arrays represent the dataset's declared allergen information; do not promise absence of cross-contamination unless a source field supports it.
- Budget may be per-item or cart-total in different contexts. Interpret request-level `under ₹X` carefully and define cart total behavior before implementation.

