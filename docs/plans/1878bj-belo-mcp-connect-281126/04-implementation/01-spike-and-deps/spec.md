# Spike and dependencies

| | |
|---|---|
| **What changes** | We learn Belo's real OAuth metadata, scopes and tool list, and the backend gets the MCP dependencies. |
| **Who notices** | Developers only. |
| **Files** | 2 new · 2 edited (`pyproject.toml`, `uv.lock`) · 0 deleted |
| **Depends on** | — |

## Today → Proposed

**Today.** Nobody on the team has seen Belo's tool names or schemas. The cloud sandbox gets a Cloudflare 403 from `b2b.belo.app`.

**Proposed.** `uv run python -m scripts.belo_probe` runs on a developer machine. It prints the protected-resource and authorization-server metadata, registers a client, opens the browser for login, then dumps `list_tools()` with schemas and annotations to `belo-tools.json`.

## Steps

- [ ] **1. Add dependencies.** `uv add "langchain[mcp]" cryptography`.
    - *Done when* `uv run python -c "from langchain.mcp import MCPAdapter; import fastmcp"` works.
- [ ] **2. Write the probe.** Here the desktop flow is fine: `fastmcp.Client(BELO_MCP_URL, auth="oauth")`, then `MCPAdapter(client).list_tools()`. Also `GET` the `.well-known` documents with `httpx` and print them.
    - *Done when* the script writes JSON with each tool's `name`, `description`, `inputSchema` and `annotations`.
- [ ] **3. Run it on Bryan's machine.** Grant both Consultar and Operar. Save the output in this plan folder as `belo-tools.json` (no tokens in it).
    - *Done when* the 4 open questions of the proposal have answers written under "Spike findings" below.

## Changes

```python
# backend/scripts/belo_probe.py  (orientative)
async def main() -> None:
    async with httpx.AsyncClient() as http:
        for url in discovery_urls(BELO_MCP_URL):
            print(url, (await http.get(url)).text)
    client = fastmcp.Client(BELO_MCP_URL, auth="oauth")   # desktop-only flow, fine for a probe
    async with MCPAdapter(client) as adapter:
        tools = await adapter.list_tools()
    dump = [{"name": t.name, "description": t.description,
             "args": t.args_schema, "mcp": t.metadata.get("mcp")} for t in tools]
    Path(OUT).write_text(json.dumps(dump, indent=2, default=str))
```

## Spike findings

_Fill in after the run:_ tool list, money tools, approval mechanism (link in result vs URL elicitation), status/confirmation tool, scopes, revocation endpoint, redirect URI rules.
