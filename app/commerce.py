import hashlib
import os
import secrets
from datetime import timedelta
from uuid import uuid4

from psycopg.types.json import Jsonb

from app.db import transaction
from app.models import (Cart, Denied, Edit, Limits, Line, Order, Profile,
                        RestaurantHit, Result, Search)
from app.policy import combine, least, matches, meal_rank, to_offer

MENU = """
SELECT d.*, r.name AS restaurant_name, r.city, r.cuisine, r.rating AS restaurant_rating,
       r.lat, r.lng, r.is_open
FROM dishes d JOIN restaurants r ON d.restaurant_id=r.id
"""
STATES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def account(db, uid, lock=False):
    sql = "SELECT profile FROM accounts WHERE id=%s AND (expires_at IS NULL OR expires_at>now())"
    row = db.execute(sql + (" FOR UPDATE" if lock else ""), (uid,)).fetchone()
    if not row:
        raise Denied("AUTH", "Account expired.", 401)
    return Profile.model_validate(row["profile"])


def origin(db, profile):
    if profile.lat is not None:
        return profile.lat, profile.lng
    row = db.execute("SELECT avg(lat) AS lat, avg(lng) AS lng FROM restaurants WHERE city=%s",
                     (profile.city,)).fetchone()
    if row["lat"] is None:
        raise Denied("SEED", "Catalogue missing. Run the seed command.", 503)
    return row["lat"], row["lng"]


def search_restaurants(uid, search: Search) -> Result:
    with transaction() as db:
        p = account(db, uid)
        if search.city is not None and search.city != p.city:
            raise Denied("CITY", "Update your profile to search another city.")
        rules = combine(p, search, Limits(diet="veg" if search.veg else "nonveg"))
        coords = origin(db, p)
        rows = db.execute(MENU + " WHERE r.city=%s AND r.is_open", (p.city,)).fetchall()
    matches_by_place = {}
    for row in rows:
        if search.restaurant_id and search.restaurant_id != row["restaurant_id"]:
            continue
        if row["price"] * search.quantity > least(p.budget, rules.max_total) or not matches(row, search):
            continue
        try:
            offer = to_offer(row, coords, p, rules)
        except Denied:
            continue
        rid = offer.restaurant_id
        if rid not in matches_by_place:
            matches_by_place[rid] = RestaurantHit(
                id=rid, name=offer.restaurant_name, city=p.city, cuisine=offer.cuisine,
                rating=row["restaurant_rating"], is_open=True, dishes=[],
            )
        matches_by_place[rid].dishes.append(offer)

    def key(item):
        return meal_rank(item, search.mealtime), -item.rating, item.eta_minutes, item.price, item.id

    hits = list(matches_by_place.values())
    for hit in hits:
        hit.dishes = sorted(hit.dishes, key=key)[:4]
    hits.sort(key=lambda hit: key(hit.dishes[0]))
    return Result(restaurants=hits[:search.limit], message="Eligible matches" if hits else "No eligible matches")


def get_menu(uid, restaurant_id):
    with transaction() as db:
        p = account(db, uid)
        coords = origin(db, p)
        rows = db.execute(MENU + " WHERE r.id=%s AND r.city=%s ORDER BY d.id",
                          (restaurant_id, p.city)).fetchall()
    if not rows:
        raise Denied("NOT_FOUND", "Restaurant not found in your city.", 404)
    if not rows[0]["is_open"]:
        raise Denied("CLOSED", "This restaurant is closed.")
    offers = []
    for row in rows:
        try:
            offer = to_offer(row, coords, p, combine(p))
        except Denied:
            continue
        if offer.price <= p.budget:
            offers.append(offer)
    return Result(dishes=offers, message="Filtered by your diet, allergens and budget.")


def basket(db, uid):
    return db.execute("SELECT items,limits,version FROM carts WHERE owner=%s FOR UPDATE",
                      (uid,)).fetchone()


def quote(db, p, state):
    rules = combine(p, Limits.model_validate(state["limits"]))
    items = state["items"]
    lines = []
    total = 0
    if items:
        coords = origin(db, p)
        rows = db.execute(MENU + " WHERE d.id=ANY(%s::text[]) ORDER BY d.id FOR SHARE OF d,r",
                          (list(items),)).fetchall()
        if len(rows) != len(items):
            raise Denied("NOT_FOUND", "A dish is no longer available.", 404)
        if len({r["restaurant_id"] for r in rows}) > 1:
            raise Denied("MIXED", "Keep one restaurant per cart. Clear it before switching.")
        for row in rows:
            offer = to_offer(row, coords, p, rules)
            units = items[offer.id]
            if type(units) is not int or not 1 <= units <= 100:
                raise Denied("QUANTITY", "Use 1 to 100 units per dish.")
            subtotal = offer.price * units
            total += subtotal
            lines.append(Line(**offer.model_dump(), quantity=units, subtotal=subtotal))
    cap = least(p.budget, rules.max_total)
    if total > cap:
        raise Denied("BUDGET", f"₹{total} exceeds your ₹{cap} limit. Reduce the quantity or update the budget.")
    return Cart(items=lines, total=total, version=state["version"], limits=rules, city=p.city,
                budget=cap, approximate_location=p.lat is None,
                eta_minutes=max((x.eta_minutes for x in lines), default=0))


def view_cart(uid):
    with transaction() as db:
        profile = account(db, uid, True)
        return Result(cart=quote(db, profile, basket(db, uid)))


def clear_privileges(db, uid):
    db.execute("DELETE FROM previews WHERE owner=%s", (uid,))
    db.execute("DELETE FROM invites WHERE owner=%s", (uid,))


def edit_locked(db, uid, p, change, guest=None):
    state = basket(db, uid)
    if change.expected_version is not None and state["version"] != change.expected_version:
        raise Denied("STALE_CART", "Your cart changed. Review it and try again.")
    items = state["items"]
    op, key = change.operation, change.dish_id
    if op == "clear":
        items.clear()
    elif op == "remove":
        if key not in items:
            raise Denied("NOT_FOUND", "That dish is not in your cart.", 404)
        del items[key]
    else:
        if op == "swap":
            if change.replace_dish_id not in items:
                raise Denied("NOT_FOUND", "Choose a current dish to replace.", 404)
            del items[change.replace_dish_id]
        if op == "set" and key not in items:
            raise Denied("NOT_FOUND", "That dish is not in your cart.", 404)
        items[key] = (0 if op == "set" else items.get(key, 0)) + change.quantity
    rules = combine(Limits.model_validate(state["limits"]), change)
    if guest:
        rules = combine(rules, guest)
    state["limits"] = rules.model_dump() if items else {}
    state["version"] += 1
    cart = quote(db, p, state)
    if guest and next(x.price for x in cart.items if x.id == key) * change.quantity > guest.budget:
        raise Denied("BUDGET", "Your contribution exceeds your budget.")
    db.execute("UPDATE carts SET items=%s,limits=%s,version=%s WHERE owner=%s",
               (Jsonb(items), Jsonb(state["limits"]), state["version"], uid))
    db.execute("DELETE FROM previews WHERE owner=%s", (uid,))
    if not items:
        clear_privileges(db, uid)
    return Result(cart=cart, message="Cart updated. Any previous preview is invalid.")


def add_to_cart(uid, change: Edit):
    with transaction() as db:
        return edit_locked(db, uid, account(db, uid, True), change)


def challenge(db, uid, snapshot, phase):
    token = secrets.token_urlsafe(32)
    ttl = max(1, min(900, int(os.getenv("PREVIEW_TTL_SECONDS", "300"))))
    row = db.execute("""
        INSERT INTO previews(owner,digest,snapshot,phase,expires_at)
        VALUES (%s,%s,%s,%s,clock_timestamp()+%s)
        ON CONFLICT(owner) DO UPDATE SET digest=excluded.digest,snapshot=excluded.snapshot,
            phase=excluded.phase,expires_at=excluded.expires_at RETURNING expires_at
        """, (uid, digest(token), Jsonb(snapshot), phase, timedelta(seconds=ttl))).fetchone()
    large = snapshot["cart"]["total"] > 2000
    return Result(code="SECOND_CONFIRMATION_REQUIRED" if phase == 2 else "PREVIEW",
                  message="Ask again for separate approval above ₹2,000." if phase == 2 else
                          "Show this preview and wait for explicit approval before placing.",
                  cart=Cart.model_validate(snapshot["cart"]), confirmation_id=token,
                  requires_second_confirmation=large, expires_at=row["expires_at"].isoformat())


def snapshot_for(db, uid, p):
    cart = quote(db, p, basket(db, uid))
    if not cart.items:
        raise Denied("EMPTY", "Add a dish before requesting a preview.")
    return {"cart": cart.model_dump(mode="json"), "address": p.address, "lat": p.lat, "lng": p.lng}


def preview_order(uid):
    with transaction() as db:
        profile = account(db, uid, True)
        return challenge(db, uid, snapshot_for(db, uid, profile), 1)


def as_order(row):
    return Order(order_id=row["id"], status=row["status"], placed_at=row["placed_at"].isoformat(),
                 cart=Cart.model_validate(row["snapshot"]["cart"]))


def decline_preview(uid, confirmation_id):
    with transaction() as db:
        account(db, uid, True)
        db.execute("DELETE FROM previews WHERE owner=%s AND digest=%s", (uid, digest(confirmation_id)))
    return Result(code="DECLINED", message="Approval withdrawn. No order placed.")


def place_order(uid, confirmation_id):
    with transaction() as db:
        p = account(db, uid, True)
        row = db.execute("SELECT * FROM previews WHERE owner=%s AND digest=%s FOR UPDATE",
                         (uid, digest(confirmation_id))).fetchone()
        if not row:
            raise Denied("INVALID_CONFIRMATION", "Request a new preview and confirm it.")
        current = snapshot_for(db, uid, p)
        if current != row["snapshot"]:
            raise Denied("STALE", "Order details changed. Request a new preview.")
        valid = db.execute("DELETE FROM previews WHERE owner=%s AND digest=%s "
                           "AND expires_at > clock_timestamp() RETURNING digest",
                           (uid, row["digest"])).fetchone()
        if not valid:
            raise Denied("EXPIRED", "Confirmation expired. Request a new preview.")
        if current["cart"]["total"] > 2000 and row["phase"] == 1:
            return challenge(db, uid, current, 2)
        step = max(1, int(os.getenv("ORDER_STEP_SECONDS", "30")))
        order = db.execute("""
            INSERT INTO orders(id,owner,receipt_hash,snapshot,status,step_seconds)
            VALUES (%s,%s,%s,%s,'PLACED',%s) RETURNING *
            """, (uuid4(), uid, row["digest"], Jsonb(current), step)).fetchone()
        db.execute("UPDATE carts SET items='{}',limits='{}',version=version+1 WHERE owner=%s", (uid,))
        clear_privileges(db, uid)
        return Result(order=as_order(order), message="Simulated order placed.")


def state_at(seconds, step):
    return STATES[min(4, max(0, int(seconds // step)))]


def progress(db, row):
    if row["status"] in ("CANCELLED", "DELIVERED"):
        return row
    status = state_at(row["age"], row["step_seconds"])
    if STATES.index(status) > STATES.index(row["status"]):
        db.execute("UPDATE orders SET status=%s WHERE id=%s", (status, row["id"]))
        row["status"] = status
    return row


ORDER_SQL = "SELECT *, extract(epoch FROM clock_timestamp()-placed_at) AS age FROM orders "


def track_order(uid, order_id, cancel=False):
    with transaction() as db:
        row = db.execute(ORDER_SQL + "WHERE id=%s AND owner=%s FOR UPDATE",
                         (order_id, uid)).fetchone()
        if not row:
            raise Denied("NOT_FOUND", "Order not found.", 404)
        progress(db, row)
        if cancel and row["status"] != "CANCELLED":
            if row["status"] not in ("PLACED", "ACCEPTED"):
                raise Denied("TOO_LATE", "Cancellation closes when preparation starts.")
            db.execute("UPDATE orders SET status='CANCELLED' WHERE id=%s", (order_id,))
            row["status"] = "CANCELLED"
        return Result(order=as_order(row))


def history(uid):
    with transaction() as db:
        rows = db.execute(ORDER_SQL + "WHERE owner=%s ORDER BY placed_at DESC LIMIT 20 FOR UPDATE",
                          (uid,)).fetchall()
        return [as_order(progress(db, row)) for row in rows]


def advance():
    with transaction() as db:
        rows = db.execute(ORDER_SQL + "WHERE status NOT IN ('DELIVERED','CANCELLED') "
                          "ORDER BY placed_at LIMIT 300 FOR UPDATE SKIP LOCKED").fetchall()
        for row in rows:
            progress(db, row)
        db.execute("DELETE FROM accounts WHERE expires_at < now()")
        db.execute("DELETE FROM sessions WHERE expires_at < now()")
        db.execute("DELETE FROM previews WHERE expires_at < now()")
        db.execute("DELETE FROM invites WHERE expires_at < now()")
