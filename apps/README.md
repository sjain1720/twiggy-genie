# Local application setup

Phase 2 provides the app skeleton, persistence schema, and dataset validation/import tools. No database is created or seeded automatically.

## API

From `apps/api`:

```sh
uv sync --group dev
uv run alembic upgrade head
uv run python -m twiggy_genie.seed --validate-only
uv run python -m twiggy_genie.seed
uv run pytest -q
uv run uvicorn twiggy_genie.main:app --reload
```

Database commands require `DATABASE_URL` to be set by the developer. The seed command inserts missing rows, preserves matching rows, and aborts on conflicting source IDs. It does not delete data. `--validate-only` does not connect to a database.

The authenticated MCP Streamable HTTP endpoint is `/mcp` and exposes the eight assignment tools. MCP clients use the same `Authorization: Bearer <token>` credentials as the REST API. For a non-local host, configure `MCP_ALLOWED_HOSTS` as a comma-separated list of allowed host header values; browser clients that send an `Origin` header also require matching comma-separated values in `MCP_ALLOWED_ORIGINS`.

The Genie agent endpoints are `POST /api/genie/chat` (JSON) and `POST /api/genie/chat/stream` (SSE); both require a bearer token. Set `GEMINI_API_KEY` in the API process environment to enable model calls; `GENIE_GEMINI_MODEL` optionally overrides the default `gemini-3.5-flash-lite`. No API key is committed or read from repository environment files. The SSE endpoint emits tool events and text chunks after the Gemini tool loop finishes; it does not stream provider tokens during generation.

## Web

From `apps/web`:

```sh
npm ci
npm run dev
```

The web app proxies `/api/*` to the API server. It defaults to `http://127.0.0.1:8000`; set `API_SERVER_ORIGIN` in the Next.js server environment to use another API origin. The browser stores its bearer token only for the current tab session. Sign-up collects the required profile fields; sign-in uses the existing account. The chat displays tool-call names/arguments and a cart panel that refreshes after replies and every 12 seconds while open.
