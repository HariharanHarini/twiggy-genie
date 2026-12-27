"""Business rules. Safety checks live here, so the API, MCP and agent all share them."""
import hashlib, json, math, re, secrets, sqlite3, time

R = {r["id"]: r for r in json.load(open("data/restaurants.json"))}
D = {d["id"]: d for d in json.load(open("data/dishes.json"))}
CITY = {c: tuple(sum(r[k] for r in R.values() if r["city"] == c) / sum(r["city"] == c for r in R.values())
        for k in ("lat", "lng")) for c in {r["city"] for r in R.values()}}
STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
db = sqlite3.connect("twiggy.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS users(token TEXT PRIMARY KEY, email TEXT UNIQUE, pw TEXT, state TEXT)")

class Refused(Exception): pass

def new_user(profile, email=None, pw=None):
    if profile.get("diet") not in ("veg", "jain", "eggetarian", "nonveg"): raise Refused("Invalid diet")
    if profile.get("city") not in CITY: raise Refused("Unsupported city")
    profile["allergens"] = [a.strip().lower().replace(" ", "_") for a in profile.get("allergens", [])]
    token = secrets.token_urlsafe(24)
    state = {"profile": profile, "cart": {}, "confirm": None, "orders": {}}
    db.execute("INSERT INTO users VALUES(?,?,?,?)", (token, email, pw, json.dumps(state))); db.commit()
    return token

def load(token):
    row = db.execute("SELECT state FROM users WHERE token=?", (token,)).fetchone()
    if not row: raise Refused("Invalid token")
    return json.loads(row[0])

def save(token, s):
    db.execute("UPDATE users SET state=? WHERE token=?", (json.dumps(s), token)); db.commit()

def eta(dish, p):
    r = R[dish["restaurant_id"]]
    lat, lng = (p["lat"], p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else CITY[p["city"]]
    km = math.hypot(r["lat"] - lat, (r["lng"] - lng) * math.cos(math.radians(lat))) * 111
    return round(dish["prep_minutes"] + km * 3)  # assumes 20 km/h

def unsafe(dish, p):
    """Reason the dish must not be ordered, or None."""
    hit = set(dish["allergens"]) & set(p["allergens"])
    if hit: return "contains " + ", ".join(sorted(hit))
    d, v = p["diet"], dish["veg_type"]
    if d in ("veg", "jain") and v != "veg": return "not vegetarian"
    if d == "jain" and not dish["jain_friendly"]: return "not Jain friendly"
    if d == "eggetarian" and v == "nonveg": return "non-veg"
    r = R[dish["restaurant_id"]]
    if not r["is_open"]: return "restaurant is closed"
    if r["city"] != p["city"]: return "restaurant is in another city"

def view_dish(d, p):
    r = R[d["restaurant_id"]]  # description is never exposed: it may hold prompt injections
    return {**{k: d[k] for k in ("id", "name", "price", "veg_type", "spice_level", "allergens", "rating")},
            "restaurant_id": r["id"], "restaurant": r["name"], "cuisine": r["cuisine"], "eta_minutes": eta(d, p)}

SWEETS = ("brownie", "gulab jamun", "rasmalai", "custard", "chikki")
GENERIC = {"jain", "veg", "vegetarian", "food", "lunch", "dinner", "meal", "light", "gluten", "free", "gluten-free"}

def search(token, query="", cuisine="", max_price=None, max_eta=None, min_rating=0.0, min_spice=1, veg_only=False):
    p = load(token)["profile"]
    words = [w for w in query.lower().split() if w not in GENERIC]
    sweet = any(w in ("dessert", "desserts", "sweet", "sweets") for w in words)
    query = "" if sweet else " ".join(words)
    out = [view_dish(d, p) for d in D.values()
           if not unsafe(d, p) and query in d["name"].lower()
           and (not sweet or any(x in d["name"].lower() for x in SWEETS))
           and cuisine.lower() in str(R[d["restaurant_id"]]["cuisine"]).lower()
           and (max_price is None or d["price"] <= max_price) and d["spice_level"] >= min_spice
           and R[d["restaurant_id"]]["rating"] >= min_rating and (not veg_only or d["veg_type"] == "veg")
           and (max_eta is None or eta(d, p) <= max_eta)]
    return sorted(out, key=lambda x: (-x["rating"], x["eta_minutes"]))[:10]

def menu(token, restaurant_id):
    p = load(token)["profile"]
    if restaurant_id not in R: raise Refused("Unknown restaurant")
    return [view_dish(d, p) for d in D.values() if d["restaurant_id"] == restaurant_id and not unsafe(d, p)]

def cart_view(s):
    items = [{"dish_id": i, "name": D[i]["name"], "qty": q, "price": D[i]["price"],
              "eta_minutes": eta(D[i], s["profile"])} for i, q in s["cart"].items()]
    total = sum(x["qty"] * x["price"] for x in items)
    budget = s["profile"].get("budget")
    return {"items": items, "total": total, "over_budget": bool(budget and total > budget)}

def view_cart(token): return cart_view(load(token))

def add_to_cart(token, dish_id, quantity=1):
    """Sets the quantity; 0 removes the dish."""
    s = load(token)
    if dish_id not in D: raise Refused("Unknown dish")
    if not 0 <= quantity <= 50: raise Refused("Quantity must be 0 to 50")
    if quantity:
        why = unsafe(D[dish_id], s["profile"])
        if why: raise Refused("Cannot add: " + why)
        if any(D[i]["restaurant_id"] != D[dish_id]["restaurant_id"] for i in s["cart"]):
            raise Refused("Cart has another restaurant. Remove those items first")
        s["cart"][dish_id] = quantity
        check_limit(s)
    else: s["cart"].pop(dish_id, None)
    s["confirm"] = None
    save(token, s)
    return cart_view(s)

def digest(s): return hashlib.sha256(json.dumps([s["cart"], s["profile"]], sort_keys=True).encode()).hexdigest()

def preview(token):
    s = load(token)
    if not s["cart"]: raise Refused("Cart is empty")
    check_limit(s)
    s["confirm"] = {"id": secrets.token_hex(8), "expires": time.time() + 300, "digest": digest(s)}
    save(token, s)
    v = cart_view(s)
    return {**v, "confirmation_id": s["confirm"]["id"], "needs_high_value_confirmation": v["total"] > 2000}

def place(token, confirmation_id, confirm_high_value=False):
    s = load(token); c = s["confirm"]
    if not c or c["id"] != confirmation_id or time.time() > c["expires"] or c["digest"] != digest(s):
        raise Refused("Invalid or expired confirmation id. Preview again")
    for i in s["cart"]:
        why = unsafe(D[i], s["profile"])
        if why: raise Refused(why)
    v = cart_view(s)
    if v["total"] > 2000 and not confirm_high_value:
        raise Refused("Above Rs 2000: ask the user again, then set confirm_high_value")
    oid = "O" + secrets.token_hex(4)
    s["orders"][oid] = {**v, "placed": time.time(), "cancelled": False}
    s["cart"], s["confirm"] = {}, None
    s.pop("limit", None)
    save(token, s)
    return track(token, oid)

def track(token, order_id):
    o = load(token)["orders"].get(order_id)
    if not o: raise Refused("Order not found")
    status = "CANCELLED" if o["cancelled"] else STAGES[min(int((time.time() - o["placed"]) // 60), 4)]
    return {"order_id": order_id, "status": status, "total": o["total"], "items": o["items"]}

def cancel(token, order_id):
    if track(token, order_id)["status"] not in STAGES[:2]: raise Refused("Too late to cancel")
    s = load(token); s["orders"][order_id]["cancelled"] = True; save(token, s)
    return track(token, order_id)

ALLERGENS = {a for d in D.values() for a in d["allergens"]}

def check_limit(s):
    total, limit = cart_view(s)["total"], s.get("limit")
    if limit and total > limit: raise Refused(f"Total Rs {total} is above your limit of Rs {limit}")

def note_price(token, text):
    """'under 300' caps this order. Times like 'under 30 minutes' are ignored."""
    m = re.search(r"\b(?:under|below|within|less than|max)\s*(?:rs\.?|₹)?\s*(\d{2,6})\b(?!\s*(?:min|km))", text.lower())
    if m:
        s = load(token); s["limit"] = int(m[1]); save(token, s)

def note_allergies(token, text):
    """Add allergies typed in chat to the profile, so code enforces them. Only ever adds."""
    t, found = text.lower(), set()
    for a in ALLERGENS | {"nut"}:
        w = a.replace("_", "[ _-]") + "s?"
        if re.search(rf"\b(no|without|avoid)\s+{w}\b|\b{w}[ -](free|allergy)\b", t) or (
                "allerg" in t and re.search(rf"\b{w}\b", t)):
            found |= {"peanut", "tree_nut"} if a == "nut" else {a}
    if found:
        s = load(token)
        s["profile"]["allergens"] = sorted(set(s["profile"]["allergens"]) | found)
        save(token, s)
