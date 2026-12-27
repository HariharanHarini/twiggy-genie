# Twiggy Genie

Food ordering over MCP: commerce API, MCP server (`/mcp`, Streamable HTTP) and the Genie chat agent (`/`).

Live URL: ADD_YOUR_RENDER_URL

## Run

    pip install -r requirements.txt
    export GROQ_API_KEY=...        # PowerShell: $env:GROQ_API_KEY="..."
    uvicorn app:app --port 8001

## Test token

    POST /api/eval/token
    {"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
Use it as `Authorization: Bearer <token>` for `/mcp`, the REST routes and the Genie page. API docs: `/docs`.

## Tests and evals

    python test_core.py
    python eval.py 25      # server must be running

### Results

| Measure               | Value                                    |
| --------------------- | ---------------------------------------- |
| Intents run           | 25                                       |
| Task success          | 16/25                                    |
| Constraint violations | 0                                        |
| Average tool calls    | 4.1                                      |
| Average latency       | 8.8 s (rate-limit waits excluded)        |
| Estimated cost        | $0.0257 (at assumed gpt-oss-120b prices) |

Intents 1-21 ran on gpt-oss-120b before a search fix. Intents 22-25 ran on
gpt-oss-20b after it, because of Groq's daily request limit.

Failed intents: 2, 5, 6, 9, 13, 15, 16, 20 and 23.

- Search matched only dish names, so words like "jain" or "dessert" could
  return nothing. This was changed, but intents 1-21 were not rerun.
- 15 and 20: the data appears to have no suitable dish, and the script
  counts a refusal as a failure.
- 6: the data has no restaurant named "Spice House 7".
- 23 (Jain, gluten free) still found nothing after the change. Not yet diagnosed.

## **Known limits**

- Allergies and price limits typed only in chat rely on the model; profile allergens and diet are enforced in code.
- No streaming or live tracking. Chat history is in memory.
- SQLite storage may reset when the host restarts.
- ETA assumes 20 km/h in a straight line; without an address, the city centre is used.
