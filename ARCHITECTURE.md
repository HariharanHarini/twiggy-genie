# Architecture
    Genie page -> genie.py (Groq tool calling) -> MCP /mcp --\
    MCP clients ------------------------------> MCP /mcp ----> core.py -> SQLite + dataset
    REST clients -----------------------------> /api/* ------/

- `core.py`: all business and safety rules, shared by every entry point.
- `app.py`: auth, REST routes and the 8 MCP tools.
- `genie.py`: chat loop. It calls the same MCP tools.

## Decisions
**Confirmation id in code.** `preview_order` creates it; `place_order` checks it. It expires in 5 minutes and stops working if the cart or profile changes.

**Ordering in Genie.** The model is not given `place_order`. Code places the order only when the user types yes, and asks twice above Rs 2000. External MCP clients do get `place_order`, so there the user's consent depends on the client.

**Guardrails.** Allergens, diet, city and closed restaurants are checked when adding and again when placing. Restaurant descriptions are never returned, so injected text does not reach a model.

**Ask or act.** Genie acts when there is a dish, taste, cuisine or price to search for, and asks one question when there is not.

**Order status.** Derived from the time since placing, one stage per minute.
