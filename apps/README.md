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

The Genie agent endpoint is `POST /api/genie/chat` and also requires a bearer token. Set `GEMINI_API_KEY` in the API process environment to enable model calls; `GENIE_GEMINI_MODEL` optionally overrides the default `gemini-3.5-flash-lite`. No API key is committed or read from repository environment files. Phase 7 returns a complete response after the Gemini tool loop; streamed UI replies and visible tool traces are Phase 8 work.

## Web

From `apps/web`:

```sh
npm ci
npm run dev
```
