# Twiggy Genie

Food ordering over MCP: a commerce API, an MCP server and the Genie chat agent.

## Live links

- Genie app: https://twiggy-genie-epko.onrender.com
- MCP endpoint (Streamable HTTP): https://twiggy-genie-epko.onrender.com/mcp
- API docs: https://twiggy-genie-epko.onrender.com/docs

The free host sleeps when idle, so the first request can take a minute.
The hosted Genie uses openai/gpt-oss-20b on Groq's free tier, which has daily limits.

## Get a test token

    POST /api/eval/token
    {"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}

Use it as `Authorization: Bearer <token>` for MCP and the REST API, or paste
only the token into the Genie page.

## Test login

    POST /api/login
    {"email":"demo@twiggy.test","password":"Demo12345"}
Returns a token (veg, peanut allergy, Bengaluru). The account is recreated on
every restart, with a new token. It is shared, so use the eval token for isolated tests.

## Setup

Python 3.10+. Settings are listed in `.env.example`; set them as environment
variables (the app does not read a `.env` file).

## Feature status

| Feature                                 | Status                                             |
| --------------------------------------- | -------------------------------------------------- |
| M1 Auth and profile                     | Partial: API only, no signup screen                |
| M2 Commerce API                         | Done; not every filter is tested                   |
| M3 MCP server                           | Done; output schemas are basic                     |
| M4 Genie agent                          | Done; multi-turn checked by hand only              |
| M5 Guardrails                           | Partial: see Known limits                          |
| M6 Evals                                | Done: 25 intents, measured before the last changes |
| Streaming tool trace, live order status | Done                                               |
| Preference memory, bonus features       | Not done                                           |

## AI usage log

| Tool           | Used for                                                                                                               |
| -------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Claude         | Wrote most of the documents, and helped debug and deploy and also for logic building and little help for writting code |
| Groq (gpt-oss) | The model inside Genie and the eval runs                                                                               |

I ran the app, tested it in MCP Inspector and the browser, and deployed it.

## MCP tools

search_restaurants, get_menu, add_to_cart, view_cart, preview_order,
place_order, track_order, cancel_order

## Run locally (PowerShell)

    pip install -r requirements.txt
    $env:GROQ_API_KEY="your-key"
    python -m uvicorn app:app --port 8001

## Tests and evals

    python test_core.py
    python eval.py 25     # server must be running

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
- 23 still found nothing after the change. Not yet diagnosed.

## Known limits

- Signup and login are API only. The profile can hold an address, but ETA
  uses lat/lng, or the city centre if they are missing.
- Common chat allergy phrases are added to the profile and enforced in code;
  other wording relies on the model.
- Price limits typed only in chat rely on the model.
- Multi-turn edits ("make it 2", swapping a dish) were checked by hand, not
  in the eval script.
- External MCP clients control the second confirmation above Rs 2000.
- Data and tokens may reset when the host restarts.
