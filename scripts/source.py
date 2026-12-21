"""Read the competition archive offline. Nothing is extracted to a caller-supplied path."""

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile, ZipFile

from pydantic import Field, TypeAdapter, ValidationError

from app.catalogue import Allergen, Catalogue, City, Dish, Name, Record, Restaurant

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip"
SHA256 = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"
MAX_BYTES = 4 * 1024 * 1024
FILES = ("README.md", "restaurants.json", "restaurants.csv", "dishes.json", "dishes.csv", "intents.json")


class SourceRestaurant(Restaurant):
    description: str = Field(min_length=1, repr=False)


class Profile(Record):
    diet: Literal["veg", "eggetarian", "jain", "nonveg"]
    allergens: list[Allergen]
    city: City
    budget: int | None = Field(default=None, gt=0)


class Intent(Record):
    id: int
    profile: Profile
    text: Name
    expect: dict[str, bool | str | int] = Field(min_length=1)


@dataclass
class AuditInput:
    catalogue: Catalogue
    intents: list[Intent]
    atypical_ids: list[str]


def read_bounded(path: Path) -> bytes:
    with path.open("rb") as source:
        return source.read(MAX_BYTES + 1)


def check_csv(content: str, records: list[dict], name: str) -> None:
    reader = csv.DictReader(io.StringIO(content, newline=""), strict=True)
    if not records or reader.fieldnames != list(records[0]):
        raise ValueError(f"{name} CSV header mismatch")
    rows = list(reader)
    if len(rows) != len(records):
        raise ValueError(f"{name} CSV row count mismatch")
    for line, (row, obj) in enumerate(zip(rows, records, strict=True), start=2):
        expected = {
            key: ";".join(value) if isinstance(value, list) else str(value)
            for key, value in obj.items()
        }
        if row != expected:
            raise ValueError(f"{name} CSV mismatch at line {line}")


def inspect_source(files: dict[str, str]) -> AuditInput:
    raw_restaurants = json.loads(files["restaurants.json"])
    raw_dishes = json.loads(files["dishes.json"])
    restaurants = TypeAdapter(list[SourceRestaurant]).validate_python(raw_restaurants)
    dishes = TypeAdapter(list[Dish]).validate_python(raw_dishes)
    intents = TypeAdapter(list[Intent]).validate_json(files["intents.json"])
    if len(intents) != 40 or {i.id for i in intents} != set(range(1, 41)):
        raise ValueError("Expected 40 unique v1 intent IDs")
    check_csv(files["restaurants.csv"], raw_restaurants, "restaurants")
    check_csv(files["dishes.csv"], raw_dishes, "dishes")
    atypical_ids = [
        r.id for r in restaurants
        if r.description != f"{r.cuisine} favourites in {r.city}, cooked fresh."
    ]
    # The anomaly counter is descriptive. Remove ALL descriptions regardless of wording.
    safe_rows = [r.model_dump(include=set(Restaurant.model_fields)) for r in restaurants]
    return AuditInput(Catalogue(restaurants=safe_rows, dishes=dishes), intents, atypical_ids)


def verify_archive(raw: bytes) -> AuditInput:
    if len(raw) > MAX_BYTES:
        raise ValueError("ZIP exceeds the v1 size limit")
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("SHA-256 mismatch. Use the original, unmodified Twiggy v1 ZIP.")
    try:
        with ZipFile(io.BytesIO(raw)) as archive:
            names = [f"twiggy_genie_v1/{name}" for name in FILES]
            if sorted(archive.namelist()) != sorted(names):
                raise ValueError("Unexpected v1 archive members")
            if sum(entry.file_size for entry in archive.infolist()) > MAX_BYTES:
                raise ValueError("Unpacked data is too large")
            files = {name: archive.read(f"twiggy_genie_v1/{name}").decode("utf-8") for name in FILES}
        return inspect_source(files)
    except (BadZipFile, UnicodeError, csv.Error, ValidationError, json.JSONDecodeError):
        raise ValueError("Invalid archive, encoding or v1 schema") from None
