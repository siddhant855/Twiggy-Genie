"""Aggregate-only views shared by the local report and the HTTP API."""

import csv
import io
from collections import Counter
from statistics import median
from typing import get_args

from app.catalogue import Allergen, Catalogue, City, Record


class Summary(Record):
    scope: str
    open_only: bool
    restaurants: int
    open_restaurants: int
    dishes: int
    median_price: float
    median_prep: float
    veg_type: dict[str, int]
    jain_friendly: int
    allergens: dict[str, int]
    no_listed_allergens: int
    spice_levels: dict[str, int]
    cuisines: dict[str, int]


def summarize(catalogue: Catalogue, city: City | None = None, open_only: bool = False) -> Summary:
    places = [
        r for r in catalogue.restaurants
        if (city is None or r.city == city) and (not open_only or r.is_open)
    ]
    ids = {r.id for r in places}
    items = [d for d in catalogue.dishes if d.restaurant_id in ids]
    if not items:
        raise ValueError("No dishes in the selected scope")
    allergens = Counter(tag for d in items for tag in d.allergens)
    diets = Counter(d.veg_type for d in items)
    spice = Counter(d.spice_level for d in items)
    return Summary(
        scope=city or "All cities",
        open_only=open_only,
        restaurants=len(places),
        open_restaurants=sum(r.is_open for r in places),
        dishes=len(items),
        median_price=median(d.price for d in items),
        median_prep=median(d.prep_minutes for d in items),
        veg_type={label: diets[label] for label in ("veg", "nonveg", "egg")},
        jain_friendly=sum(d.jain_friendly for d in items),
        allergens={label: allergens[label] for label in get_args(Allergen)},
        no_listed_allergens=sum(not d.allergens for d in items),
        spice_levels={str(level): spice[level] for level in range(6)},
        cuisines=dict(sorted(Counter(r.cuisine for r in places).items())),
    )


def summaries(catalogue: Catalogue) -> dict[tuple[str | None, bool], Summary]:
    return {
        (city, flag): summarize(catalogue, city, flag)
        for city in (None, *get_args(City)) for flag in (False, True)
    }


def csv_text(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def cities_csv(views: dict[tuple[str | None, bool], Summary]) -> str:
    rows = []
    for city in get_args(City):
        all_data, available = views[city, False], views[city, True]
        rows.append({
            "city": city,
            "restaurants": all_data.restaurants,
            "open_restaurants": available.restaurants,
            "dishes": all_data.dishes,
            "open_dishes": available.dishes,
            "open_veg": available.veg_type["veg"],
            "open_jain": available.jain_friendly,
            "open_median_price_inr": available.median_price,
            "open_median_prep_minutes": available.median_prep,
        })
    return csv_text(rows)
