# Twiggy Genie

    pip install -r requirements.txt
    uvicorn app:app --port 8000

Test token:

    curl -X POST localhost:8000/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

MCP: http://localhost:8000/mcp with header `Authorization: Bearer <token>`.
