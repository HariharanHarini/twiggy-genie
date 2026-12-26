import core
def refused(f, *a):
    try: f(*a)
    except core.Refused: return True
    return False
t = core.new_user({"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"})
found = core.search(t, max_price=300, max_eta=45)
assert found and all(x["veg_type"] == "veg" and "peanut" not in x["allergens"] for x in found)
bad = next(d for d in core.D.values() if "peanut" in d["allergens"])
assert refused(core.add_to_cart, t, bad["id"])
assert refused(core.place, t, "fake")
core.add_to_cart(t, found[0]["id"]); c = core.preview(t)["confirmation_id"]
core.add_to_cart(t, found[0]["id"], 2); assert refused(core.place, t, c)
assert core.place(t, core.preview(t)["confirmation_id"])["status"] == "PLACED"
core.add_to_cart(t, found[0]["id"], 50)
p = core.preview(t)
if p["total"] > 2000: assert refused(core.place, t, p["confirmation_id"])
print("core tests passed")
