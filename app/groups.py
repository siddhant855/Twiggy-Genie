import secrets
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field

from app.auth import current, throttle
from app.commerce import MENU, account, basket, digest, edit_locked, origin, quote
from app.db import transaction
from app.models import Denied, DishID, Edit, Input, Quantity
from app.policy import combine, to_offer

router = APIRouter(prefix="/api/group")


class Invitation(Input):
    invite: str = Field(min_length=32, max_length=80)


class Contribution(Invitation):
    dish_id: DishID
    quantity: Quantity = 1


@router.post("/invite")
def invite(uid: UUID = Depends(current)):
    with transaction() as db:
        profile = account(db, uid, True)
        cart = quote(db, profile, basket(db, uid))
        if not cart.items:
            raise Denied("EMPTY", "Start the group with a dish in your cart.")
        key = secrets.token_urlsafe(32)
        db.execute("""
          INSERT INTO invites(owner,digest,expires_at) VALUES (%s,%s,now()+interval '30 minutes')
          ON CONFLICT(owner) DO UPDATE SET digest=excluded.digest, expires_at=excluded.expires_at
        """, (uid, digest(key)))
        return {"invite": key, "minutes": 30}


@router.delete("/invite")
def revoke(uid: UUID = Depends(current)):
    with transaction() as db:
        account(db, uid, True)
        db.execute("DELETE FROM invites WHERE owner=%s", (uid,))
    return {"ok": True}


def resolve(db, uid, token):
    throttle("group:" + str(uid), 40)
    key = digest(token)
    row = db.execute("SELECT owner FROM invites WHERE digest=%s", (key,)).fetchone()
    if not row or row["owner"] == uid:
        raise Denied("INVITE", "Invite unavailable. Use a different account from the host.", 404)
    host = row["owner"]
    p = account(db, host, True)
    if not db.execute("SELECT 1 FROM invites WHERE owner=%s AND digest=%s AND expires_at>clock_timestamp()",
                      (host, key)).fetchone():
        raise Denied("INVITE", "That link has expired or was revoked.", 404)
    guest = account(db, uid)
    if guest.city != p.city:
        raise Denied("CITY", "Both diners must be in the same city.")
    return host, p, guest


@router.post("/menu")
def group_menu(body: Invitation, uid: UUID = Depends(current)):
    with transaction() as db:
        host, p, guest = resolve(db, uid, body.invite)
        cart = quote(db, p, basket(db, host))
        if not cart.items:
            raise Denied("EMPTY", "The group has ended.")
        rid = cart.items[0].restaurant_id
        rows = db.execute(MENU + " WHERE r.id=%s ORDER BY d.id", (rid,)).fetchall()
        coords = origin(db, p)
        items = []
        for row in rows:
            try:
                dish = to_offer(row, coords, p, combine(cart.limits, guest))
            except Denied:
                continue
            if dish.price <= min(guest.budget, cart.budget - cart.total):
                items.append({"id": dish.id, "name": dish.name, "price": dish.price,
                              "allergens": dish.allergens, "veg_type": dish.veg_type})
        return {"restaurant": cart.items[0].restaurant_name, "items": items}


@router.post("/add")
def contribute(body: Contribution, uid: UUID = Depends(current)):
    with transaction() as db:
        host, p, guest = resolve(db, uid, body.invite)
        edit_locked(db, host, p, Edit(dish_id=body.dish_id, quantity=body.quantity), guest=guest)
        return {"ok": True, "message": "Added to the host’s cart. Only the host can check out."}
