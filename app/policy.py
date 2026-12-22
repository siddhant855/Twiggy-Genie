import math
import re
from datetime import datetime, timedelta, timezone

from app.models import Denied, Dish, Limits, Offer, Profile, Search

DIETS = ("jain", "veg", "eggetarian", "nonveg")
INDIA = timezone(timedelta(hours=5, minutes=30))


def least(*values):
    return min((v for v in values if v is not None), default=None)


def combine(*rules) -> Limits:
    return Limits(
        diet=min((r.diet for r in rules), key=DIETS.index),
        allergens=sorted({tag for r in rules for tag in r.allergens}),
        max_total=least(*(getattr(r, "max_total", None) for r in rules)),
        max_eta_minutes=least(*(getattr(r, "max_eta_minutes", None) for r in rules)),
    )


def permitted(dish: Dish, rule: Limits):
    if set(dish.allergens) & set(rule.allergens):
        raise Denied("ALLERGEN", "This dish contains an excluded allergen.")
    if rule.diet == "jain" and not dish.jain_friendly:
        raise Denied("DIET", "This dish is not marked Jain-friendly.")
    if (rule.diet in ("veg", "jain") and dish.veg_type != "veg") or (
        rule.diet == "eggetarian" and dish.veg_type == "nonveg"
    ):
        raise Denied("DIET", "This dish conflicts with the selected diet.")


def distance(lat1, lng1, lat2, lng2):
    a, b, c, d = map(math.radians, (lat1, lng1, lat2, lng2))
    h = math.sin((a - c) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((b - d) / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, max(0, h))))


def to_offer(row, origin, profile: Profile, limits: Limits) -> Offer:
    if row["city"] != profile.city:
        raise Denied("CITY", "This restaurant is outside your city.")
    if not row["is_open"]:
        raise Denied("CLOSED", "This restaurant is closed.")
    dish = Dish.model_validate({k: row[k] for k in Dish.model_fields})
    permitted(dish, limits)
    km = distance(*origin, row["lat"], row["lng"])
    travel = math.ceil(km * 60 / 25)
    eta = dish.prep_minutes + travel
    if limits.max_eta_minutes is not None and eta > limits.max_eta_minutes:
        raise Denied("ETA", "Delivery would take longer than your limit.")
    return Offer(**dish.model_dump(), restaurant_name=row["restaurant_name"], cuisine=row["cuisine"],
                 distance_km=round(km, 2), travel_minutes=travel, eta_minutes=eta)


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def matches(row, search: Search):
    if row["restaurant_rating"] < search.min_rating or row["id"] == search.exclude_dish_id:
        return False
    if not search.min_spice <= row["spice_level"] <= search.max_spice:
        return False
    if search.cuisine and normalized(search.cuisine).rstrip("s") != normalized(row["cuisine"]).rstrip("s"):
        return False
    if search.max_price is not None and row["price"] > search.max_price:
        return False
    if not search.query:
        return True
    tokens = normalized(search.query).split()
    if not tokens:
        return False
    for value in (row["name"], row["restaurant_name"], row["cuisine"], row["id"], row["restaurant_id"]):
        words = normalized(value).split()
        if all(any(w.rstrip("s") == t.rstrip("s") for w in words) for t in tokens):
            return True
    return False


def meal_rank(offer, enabled):
    if not enabled:
        return 0
    hour = datetime.now(INDIA).hour
    choices = ("South Indian", "Healthy") if 5 <= hour < 11 else (
        ("Street Food", "Desserts") if 16 <= hour < 19 else ("North Indian", "Biryani", "Chinese")
    )
    return int(offer.cuisine not in choices)
