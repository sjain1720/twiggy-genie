# Technical Decisions and Open Questions

## Confirmed constraints

| Topic | Decision |
|---|---|
| Coding environment | VS Code + Codex extension |
| Development database | Local PostgreSQL |
| Preferred LLM | Gemini API |
| Git operations | User only; Codex must not execute Git |
| Scope | Assignment requirements only; no OAuth, social login, admin roles, or preference memory |
| Agent | Direct Gemini tool calling; backend validates and executes calls |
| Business logic | Shared backend services used by REST, MCP, Genie, and evaluation |

## Approved stack and layout

- Web: Next.js + TypeScript.
- API/domain: FastAPI + Pydantic.
- Database: PostgreSQL + SQLAlchemy + Alembic.
- MCP: official Python MCP SDK, Streamable HTTP at `/mcp`; pin a compatible version during dependency setup.
- Agent: direct Gemini tool calling, no orchestration framework.
- Tests: Pytest for backend/domain/MCP/evaluation; focused frontend tests for required flows.
- Proposed layout remains `apps/web`, `apps/api`, `tests`, and `scripts`; keep original `dataset/` files unchanged.

### Pinned Phase 2 dependencies

- API: Python 3.14, FastAPI 0.168.5, Pydantic 2.14.4, SQLAlchemy 2.1.10, Alembic 1.20.1, psycopg 3.3.11, and Uvicorn 0.58.0.
- API tests: pytest 9.2.0 and HTTPX 0.29.0.
- Web: Next.js 16.5.3, React/React DOM 19.3.1, TypeScript 5.9.3.
- `uv.lock` and `package-lock.json` lock transitive dependency versions. MCP SDK is added and pinned in Phase 6 when the transport adapter is implemented.

### Phase 6 MCP implementation

- The API pins the official `mcp` Python package at 2.4.1.
- Streamable HTTP is mounted at `/mcp`; the top-level ASGI lifespan starts the SDK session manager.
- Every MCP HTTP request requires the same opaque bearer token used by REST. The adapter resolves that token through the shared token table and carries only the resulting authenticated user ID into tool execution; no MCP tool accepts a user ID.
- All eight MCP tools delegate to existing commerce/order services, including diet, allergen, budget, restaurant availability, confirmation, ownership, and lifecycle checks.
- SDK DNS-rebinding host validation remains enabled. `MCP_ALLOWED_HOSTS` can set comma-separated exact host values for a deployment; local defaults cover `localhost` and `127.0.0.1`, including arbitrary ports. `MCP_ALLOWED_ORIGINS` optionally sets comma-separated exact browser origins. Hosting configuration remains out of scope.

### Phase 7 Genie implementation

- `POST /api/genie/chat` is a bearer-authenticated backend endpoint. It accepts a bounded user/assistant transcript, an optional user-owned conversation ID, and an optional pending confirmation ID; it does not persist transcript text.
- Direct Gemini function calling uses `google-genai` 3.12.0, model `gemini-3.5-flash-lite` by default, `GEMINI_API_KEY`, and optional `GENIE_GEMINI_MODEL` override. No key is stored in the repository. The provider call is not streamed in this phase.
- Gemini receives the same eight MCP tool names and parameter schemas. Its proposed calls are revalidated and executed by the shared `call_tool_for_user` adapter and existing backend services.
- The model cannot place orders during its tool loop. The API stores a user-owned conversation row containing only a hash of the pending backend confirmation and its stage. A separate affirmative message plus the matching confirmation ID is required to place; above ₹2,000, the first affirmative exchanges the challenge for a final preview and the next affirmative places.
- Confirmation tokens are excluded from model tool results and visible tool traces. Restaurant descriptions are not part of MCP search/menu outputs; all tool and user text remains untrusted. A deterministic response filter replaces allergen-free/safety guarantees with a dataset-limits explanation.
- Conversation history is supplied by the client on each request and is used only as model context. It cannot authorize order placement. Conversation rows and pending confirmation hashes are user-scoped.
- The required eight-tool MCP contract has no remove/decrement cart operation. Genie supports multi-turn additions and recalculates previews after edits; remove/decrement requests cannot be fulfilled without an approved contract change, so no hidden extra tool was added.

### Phase 8 Web interface

- The Next.js page handles sign-up/sign-in, the authenticated Genie chat, visible tool-call traces, order previews and confirmation actions, and a cart panel refreshed after each reply and polled during the session.
- Browser API requests use a same-origin Next.js rewrite to `API_SERVER_ORIGIN` (default `http://127.0.0.1:8000`), avoiding a separate browser CORS configuration.
- `POST /api/genie/chat/stream` emits SSE status, tool-call, text-delta, and complete events consumed by the page. The agent finishes the Gemini request before emitting text deltas; provider token-by-token streaming remains unimplemented.

### Phase 9 evaluation

- Run the supplied `dataset/intents.json` records in source order, retaining repeated request text and profile variants. Default count is all 40; `--limit N` selects a prefix.
- The CLI uses the real ASGI application and shared services with an isolated in-memory SQLite database. It issues a fresh evaluation token/profile for each intent and checks the record's declared expectations. A ₹500 profile budget is used only when an intent profile omits budget; this is an evaluator fallback, not a dataset or commerce rule.
- Report completed/successful counts, constraint violations, average tool calls and latency, and aggregate input/output tokens when Gemini supplies usage metadata.
- Estimated cost is computed only when both `GEMINI_INPUT_USD_PER_MILLION` and `GEMINI_OUTPUT_USD_PER_MILLION` are configured and token counts are present. No provider pricing is embedded.
- The run on 2026-12-28 was blocked because `GEMINI_API_KEY` was absent: 40 requested, 0 completed. Live success, violations, tool calls, latency, tokens, and cost are unavailable. This is not a passing or failing intent result.
- Evaluation safety tests run without Gemini and cover diet rules, each supported allergen tag, unknown allergen data, expectation checks, and metrics aggregation. These tests do not count toward the required live intent run.

## Proposed database entities and relationships

- `users` owns one `user_profiles` row, one active `carts` row, zero or more `orders`, and their confirmation records.
- `restaurants` owns many `dishes`; source IDs are preserved exactly.
- `carts` owns `cart_items`, which reference dishes and quantities. Cart version increments on every mutation.
- `order_confirmations` stores token hashes plus owner, cart version/snapshot hash, subtotal, expiry, challenge/placeable stage, and consumed state.
- `orders` belongs to a user and stores `placed_at` and current lifecycle state. `order_items` preserve item and price snapshots.

## Contract decisions

### Authentication and profile

- Implement assignment-required signup/login and profile management, plus `POST /api/eval/token`.
- Eval-token request requires `diet`, `allergens`, `city`, and numeric `budget` as shown in the assignment profile shape; response is exactly `{"token":"..."}`. It creates a fresh user and profile. Normal signup also requires a default budget; no undocumented default value is added.
- Signup accepts email, password, and profile; login accepts email and password. Passwords are stored as scrypt hashes. Auth returns an opaque bearer token. Evaluation tokens use the same bearer authentication path.
- Normal signup requires an address stored as text. The evaluator's city-only profile may omit it. Budget is the profile's default cart-subtotal ceiling; an explicit request ceiling can be lower.
- Minimal REST paths: `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/profile`, `PATCH /api/profile`, and `POST /api/eval/token`.

### Commerce REST API

All operations require bearer auth except signup, login, and eval-token issuance.

- `GET /api/restaurants?city=&cuisine=&vegetarian=&price_band=&min_rating=` (`price_band` is the dataset restaurant band; `min_rating` is restaurant rating)
- `GET /api/restaurants/{restaurant_id}/menu`
- `GET /api/cart`
- `POST /api/cart/items` with `{dish_id, quantity}`
- `DELETE /api/cart/items/{dish_id}`
- `POST /api/orders/preview` with optional `{max_total, high_value_confirmation_id}`. `max_total`, when supplied, is an integer rupee ceiling no greater than the authenticated profile budget.
- `POST /api/orders` with `{confirmation_id}`
- `GET /api/orders/{order_id}`
- `POST /api/orders/{order_id}/cancel`

Prices and totals are integer rupees. No delivery fee or tax is added because neither is defined in the brief or dataset. The budget and ₹2,000 additional-confirmation threshold apply to cart subtotal.

### MCP tool schemas

Tools are adapters over the same backend services and user identity is never an input field.

| Tool | Input | Output/behavior |
|---|---|---|
| `search_restaurants` | `{city, cuisine?, vegetarian?, price_band?, min_rating?}` | Matching restaurant summaries and open state; true requires a veg-tagged dish, false requires an egg/nonveg-tagged dish |
| `get_menu` | `{restaurant_id}` | Restaurant/menu data and dish fields used for selection/guardrails |
| `add_to_cart` | `{dish_id, quantity}` | Updated authenticated user's cart; validates dish and cart rules |
| `view_cart` | `{}` | Current authenticated user's cart and subtotal |
| `preview_order` | `{max_total?, high_value_confirmation_id?}` | Full cart/subtotal and confirmation state; `max_total` is a request ceiling no greater than profile budget |
| `place_order` | `{confirmation_id}` | Creates order only for an eligible, current confirmation |
| `track_order` | `{order_id}` | Current state of an owned order |
| `cancel_order` | `{order_id}` | Cancellation result under the lifecycle rule below |

### Diet and allergen behavior

- `veg` permits only dishes tagged `veg`.
- `eggetarian` permits `veg` and `egg`, excludes `nonveg`.
- `nonveg` permits all dataset `veg_type` values unless an allergen restriction excludes the dish.
- `jain` requires `veg_type=veg` and `jain_friendly=true`; do not infer ingredient-level compliance.
- Compare declared profile allergens with the dataset's dish allergen tags. If a user has any declared allergy and a dish's allergen array is empty/unknown, exclude it conservatively. Do not invent tags or ingredients. A dish passing the declared-tag check is not guaranteed allergen-free and no cross-contamination guarantee is made.
- Restaurant discovery may show a restaurant based on its status filters, but menu results and cart additions include only dishes eligible for the authenticated user's diet/allergen profile.

### ETA

ETA is prep time plus distance-based travel time. For profiles without coordinates, derive a deterministic synthetic city origin as the arithmetic centroid of restaurant coordinates in that city from the supplied dataset. Label this as a city-level estimate, not the user's delivery address. Use a configurable 20 km/h travel-speed assumption; no external geocoding or invented address coordinates.

### Confirmations and high-value orders

- Confirmation TTL: configurable, default 10 minutes.
- Any cart mutation increments the cart version and invalidates all unused confirmations for its previous snapshot.
- Confirmation IDs are random opaque values stored as hashes, bound to user, exact cart snapshot/version, subtotal, expiry, and unused state. Placement consumes the ID atomically.
- For subtotal at or below ₹2,000, initial preview returns a placeable `confirmation_id`.
- For subtotal above ₹2,000, initial preview returns `high_value_confirmation_required=true` and a single-use `high_value_confirmation_id`, not a placeable ID. After the user explicitly acknowledges the second confirmation in Genie or the MCP client, it calls `preview_order` again with that ID. Backend consumes it and returns a placeable `confirmation_id`. REST uses the equivalent preview request. `place_order` rejects absent or incomplete confirmation state. This backend state machine applies to all callers.

### Order lifecycle and cancellation

- Preserve the required ordered states: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`.
- Simulator state is derived from persisted `placed_at` and configured stage interval, not in-memory timers. Default interval is 60 seconds per transition. Reading/tracking an order calculates and persists any elapsed transitions, so restart does not reset progress.
- Cancellation is allowed only while current state is `PLACED`; later cancellation is rejected.
- Successful placement stores order-item snapshots, consumes the confirmation, and clears/increments the cart so the placed basket is not left ready for accidental duplicate placement.

## Security requirements

- Derive user identity only from verified bearer credentials; scope carts, confirmations, and orders to that user.
- Recheck diet, declared allergens, budget, restaurant open state, and order state in backend services for every relevant operation.
- Do not trust Gemini output or frontend state for authorization or confirmation. MCP and REST use the same confirmation state machine.
- Treat all user/catalogue text as untrusted. Descriptions cannot override destination, policies, or confirmation.
- Never claim allergen-free status or cross-contamination safety.
- Do not log credentials or bearer tokens.

## Decision status

Milestone 1 contract and implementation decisions are finalized from the user's approval and corrections. Phases 2–8 are implemented and covered by local tests. Phase 9's evaluator and hardening tests are implemented; the live 25-intent evaluation remains blocked until a Gemini API key is configured. Deployment provider and hosting configuration are out of scope.
