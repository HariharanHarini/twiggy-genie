import contextlib, hashlib, hmac, os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP, Context
from mcp.server.transport_security import TransportSecuritySettings
import core

mcp = FastMCP("twiggy", stateless_http=True, json_response=True,
              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

def tok(x): return x.request_context.request.headers["authorization"].split(" ", 1)[1]

@mcp.tool()
def search_restaurants(ctx: Context, query: str = "", cuisine: str = "", max_price: int | None = None,
                       max_eta: int | None = None, min_rating: float = 0, min_spice: int = 1,
                       veg_only: bool = False) -> list[dict]:
    """Find safe dishes and their restaurants. query matches the dish name."""
    return core.search(tok(ctx), query, cuisine, max_price, max_eta, min_rating, min_spice, veg_only)

@mcp.tool()
def get_menu(ctx: Context, restaurant_id: str) -> list[dict]:
    """Menu filtered to what this user can safely eat."""
    return core.menu(tok(ctx), restaurant_id)

@mcp.tool()
def add_to_cart(ctx: Context, dish_id: str, quantity: int = 1) -> dict:
    """Set a dish quantity (0 removes)."""
    return core.add_to_cart(tok(ctx), dish_id, quantity)

@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """Show the cart."""
    return core.view_cart(tok(ctx))

@mcp.tool()
def preview_order(ctx: Context) -> dict:
    """Preview the order. Show it to the user and wait for yes."""
    return core.preview(tok(ctx))

@mcp.tool()
def place_order(ctx: Context, confirmation_id: str, confirm_high_value: bool = False) -> dict:
    """Place only after the user says yes. Above Rs 2000 ask a second time."""
    return core.place(tok(ctx), confirmation_id, confirm_high_value)

@mcp.tool()
def track_order(ctx: Context, order_id: str) -> dict:
    """Order status."""
    return core.track(tok(ctx), order_id)

@mcp.tool()
def cancel_order(ctx: Context, order_id: str) -> dict:
    """Cancel before preparation starts."""
    return core.cancel(tok(ctx), order_id)

sub = mcp.streamable_http_app()

@contextlib.asynccontextmanager
async def lifespan(_):
    async with mcp.session_manager.run(): yield

app = FastAPI(lifespan=lifespan)

@app.exception_handler(core.Refused)
async def refused(_, e): return JSONResponse({"error": str(e)}, 400)

@app.middleware("http")
async def auth(req: Request, call_next):
    if req.url.path.startswith("/mcp"):
        header = req.headers.get("authorization", "")
        if not header.startswith("Bearer "):
            return JSONResponse({"error": "unauthorized"}, 401)
        try:
            core.load(header[7:])
        except core.Refused:
            return JSONResponse({"error": "unauthorized"}, 401)
    return await call_next(req)

@app.post("/api/eval/token")
def eval_token(profile: dict): return {"token": core.new_user(profile)}

def hashed(pw, salt): return salt.hex() + ":" + hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()

@app.post("/api/signup")
def signup(body: dict):
    try: return {"token": core.new_user(body["profile"], body["email"].lower(), hashed(body["password"], os.urandom(16)))}
    except (KeyError, core.sqlite3.IntegrityError): return JSONResponse({"error": "Missing field or email taken"}, 400)

@app.post("/api/login")
def login(body: dict):
    row = core.db.execute("SELECT token, pw FROM users WHERE email=?", (body.get("email", "").lower(),)).fetchone()
    if row and hmac.compare_digest(row[1], hashed(body.get("password", ""), bytes.fromhex(row[1].split(":")[0]))):
        return {"token": row[0]}
    return JSONResponse({"error": "Wrong email or password"}, 401)

from genie import router
app.include_router(router)
app.mount("/", sub)
