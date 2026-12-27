---
name: mcp-contract
description: Implement and verify Twiggy authenticated Streamable HTTP MCP tools and schemas.
---


# MCP Contract Development

Use this skill for the `/mcp` endpoint, MCP tools, authentication, and MCP client interoperability.

- Use the official Python MCP SDK after verifying the selected version/API.
- Use Streamable HTTP transport at the exact `/mcp` path.
- Expose exactly the required tool names: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- Give each tool explicit typed input/output schemas and useful descriptions.
- Authenticate each request with bearer token; resolve user identity server-side.
- Never accept user identity as an authorization argument from the LLM.
- Delegate to shared commerce services; do not duplicate business logic.
- `place_order` must require a valid, unexpired, unused preview confirmation bound to the same user and unchanged cart snapshot.
- Test invalid/missing/expired/replayed/wrong-user/stale-cart confirmations.
- Verify with MCP Inspector or another real MCP client; do not claim compatibility without doing so.
- Never run Git.
