from typing import Annotated, Literal, get_args
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.catalogue import Allergen, City, Dish, RestaurantID

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
DishID = Annotated[str, Field(pattern=r"^D[0-9]{4}$")]
Amount = Annotated[int, Field(ge=1, le=100000)]
Quantity = Annotated[int, Field(ge=1, le=100, strict=True)]
Confirmation = Annotated[str, Field(min_length=16, max_length=128)]
Operation = Literal["add", "set", "remove", "swap", "clear"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Restrictions(Input):
    diet: Diet = "nonveg"
    allergens: list[Allergen] = Field(default_factory=list, max_length=7)

    @field_validator("allergens", mode="before")
    @classmethod
    def canonical(cls, values):
        if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
            raise ValueError("Expected a list of allergens")
        aliases = {"peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
                   "milk": "dairy", "eggs": "egg", "tree_nuts": "tree_nut", "soya": "soy"}
        labels = [v.lower().strip().replace(" ", "_").replace("-", "_") for v in values]
        return sorted({aliases.get(v, v) for v in labels})


class Profile(Restrictions):
    diet: Diet
    city: City
    budget: int = Field(default=500, ge=1, le=100000, strict=True)
    address: str = Field(default="City centre (simulated)", min_length=2, max_length=220)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    remember: bool = False

    @field_validator("city", mode="before")
    @classmethod
    def normalize_city(cls, v):
        if isinstance(v, str):
            return next((c for c in get_args(City) if c.lower() == v.strip().lower()), v)
        return v

    @model_validator(mode="after")
    def coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both coordinates or neither")
        return self


class Limits(Restrictions):
    max_total: Amount | None = None
    max_eta_minutes: int | None = Field(default=None, ge=1, le=500)


class Search(Limits):
    query: str = Field(default="", max_length=120)
    cuisine: str = Field(default="", max_length=60)
    city: City | None = None
    restaurant_id: RestaurantID | None = None
    veg: bool = False
    max_price: Amount | None = None
    min_rating: float = Field(default=0, ge=0, le=5)
    min_spice: int = Field(default=0, ge=0, le=5)
    max_spice: int = Field(default=5, ge=0, le=5)
    quantity: int = Field(default=1, ge=1, le=100)
    limit: int = Field(default=10, ge=1, le=20)
    exclude_dish_id: DishID | None = None
    mealtime: bool = False


class Edit(Limits):
    dish_id: DishID | None = None
    quantity: Quantity = 1
    operation: Operation = "add"
    replace_dish_id: DishID | None = None
    expected_version: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_op(self):
        if self.operation != "clear" and not self.dish_id:
            raise ValueError("A dish_id is required")
        if (self.operation == "swap") != (self.replace_dish_id is not None):
            raise ValueError("Use replace_dish_id only for swaps")
        return self


class Place(Input):
    confirmation_id: Confirmation


class Offer(Dish):
    restaurant_name: str
    cuisine: str
    distance_km: float
    travel_minutes: int
    eta_minutes: int


class RestaurantHit(BaseModel):
    id: str
    name: str
    city: City
    cuisine: str
    rating: float
    is_open: bool
    dishes: list[Offer]


class Line(Offer):
    quantity: int
    subtotal: int


class Cart(BaseModel):
    items: list[Line]
    version: int
    total: int
    eta_minutes: int
    city: City
    budget: int
    approximate_location: bool
    limits: Limits


class Order(BaseModel):
    order_id: UUID
    status: Literal["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]
    placed_at: str
    cart: Cart


class Result(BaseModel):
    ok: bool = True
    code: str = "OK"
    message: str = ""
    restaurants: list[RestaurantHit] | None = None
    dishes: list[Offer] | None = None
    cart: Cart | None = None
    confirmation_id: str | None = None
    expires_at: str | None = None
    requires_second_confirmation: bool = False
    order: Order | None = None


class Denied(Exception):
    def __init__(self, code: str, message: str, status: int = 409):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status

    def result(self):
        return Result(ok=False, code=self.code, message=self.message)
