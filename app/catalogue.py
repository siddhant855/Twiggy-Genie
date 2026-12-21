"""The runtime accepts only explicitly approved v1 catalogue fields."""

import json
import os
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
City = Literal["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"]
Allergen = Literal["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
Name = Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
RestaurantID = Annotated[str, Field(pattern=r"^R[0-9]{3}$")]
Rating = Annotated[float, Field(ge=0, le=5)]


def data_dir() -> Path:
    setting = os.getenv("TWIGGY_DATA_DIR") or dotenv_values(ROOT / ".env").get("TWIGGY_DATA_DIR")
    return (ROOT / (setting or "data")).resolve()


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Restaurant(Record):
    id: RestaurantID
    name: Name
    city: City
    cuisine: Name
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    rating: Rating
    open_hours: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class Dish(Record):
    id: str = Field(pattern=r"^D[0-9]{4}$")
    restaurant_id: RestaurantID
    name: Name
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[Allergen]
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: Rating

    @model_validator(mode="after")
    def check_labels(self):
        if len(set(self.allergens)) != len(self.allergens):
            raise ValueError("Repeated allergen")
        if self.jain_friendly and self.veg_type != "veg":
            raise ValueError("Jain-friendly flag conflicts with diet")
        if self.veg_type == "egg" and "egg" not in self.allergens:
            raise ValueError("Missing egg label")
        if self.veg_type == "veg" and "egg" in self.allergens:
            raise ValueError("Egg label conflicts with vegetarian flag")
        return self


class Catalogue(Record):
    restaurants: list[Restaurant] = Field(min_length=120, max_length=120)
    dishes: list[Dish] = Field(min_length=3000, max_length=3000)

    @model_validator(mode="after")
    def check_v1(self):
        restaurant_ids = {f"R{i:03d}" for i in range(1, 121)}
        if {r.id for r in self.restaurants} != restaurant_ids:
            raise ValueError("Missing or duplicate restaurant ID")
        if {d.id for d in self.dishes} != {f"D{i:04d}" for i in range(1, 3001)}:
            raise ValueError("Missing or duplicate dish ID")
        if Counter(d.restaurant_id for d in self.dishes) != {key: 25 for key in restaurant_ids}:
            raise ValueError("Every restaurant must have exactly 25 linked dishes")
        if set(Counter(r.city for r in self.restaurants).values()) != {20}:
            raise ValueError("Expected 20 restaurants per city")
        return self


def load_catalogue(path: Path | None = None) -> Catalogue:
    source = path or data_dir() / "catalogue.json"
    try:
        return Catalogue.model_validate(json.loads(source.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        raise RuntimeError(
            "Catalogue missing or invalid. Run python -m scripts.prepare_data --help."
        ) from None
