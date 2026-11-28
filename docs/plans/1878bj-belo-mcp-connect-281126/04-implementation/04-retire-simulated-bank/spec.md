# Retire the simulated bank

| | |
|---|---|
| **What changes** | The simulated bank, its seed data and the cards feature are removed. Balances come from Belo. |
| **Who notices** | Developers (no more seeded data). Console users lose the cards page, because Belo MCP has no cards. |
| **Files** | ~2 new · ~8 edited · ~8 deleted |
| **Depends on** | [MCP tools](../03-mcp-tools/spec.md); merge after the foundation branch |

## Steps

- [ ] **1. `accounts` reads Belo.** `AccountsService.balances(owner_id)` calls the Belo balance tool through `BeloGatewayClient.read(owner_id, tool)`. It maps the result to `AccountBalance`. `find_balance` (used by the rules engine) does the same. If the user is not connected, return `[]`, and the console shows the connect banner.
- [ ] **2. Delete.** Remove `belo_gateway/simulated.py`, `belo_gateway/port.py`, `scripts/seed_demo_bank.py`, `scripts/demo_history.py` (if the foundation branch has landed), the `cards` module, client, contract and router, and their tests.
- [ ] **3. Drop the tables.** Run `uv run alembic -n product revision --autogenerate -m "drop simulated bank"`. Check that autogenerate drops only the simulated tables.
- [ ] **4. Fake Belo for tests.** Add `tests/fake_belo.py`: a `fastmcp.FastMCP("belo-fake")` with balance, movements and transfer tools (the transfer returns an approval link). It uses the annotations from the spike. Tests reach it through `fastmcp.Client(server)` (in-memory transport), injected through `BeloGatewayService`'s session factory.
    - *Done when* `test_agent_flow` passes the CER-60 cases (EXECUTE → `AWAITING_BELO`, REVIEW, BLOCK) with no network.

> [!WARNING]
> The foundation branch extends `seed_demo_bank.py` with 60 days of history for its event demo. Coordinate first. Rebase this module on it and point that demo at Belo's movements tool, or keep it out of the seed.
