import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pydantic import ValidationError

from app.catalogue import ROOT, Catalogue, Dish, Restaurant, data_dir, load_catalogue
from scripts.prepare_data import prepare
from scripts.source import MAX_BYTES, check_csv, read_bounded, verify_archive


class CatalogueChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = read_bounded(data_dir() / "twiggy_genie_v1.zip")
        cls.source = verify_archive(cls.raw)
        cls.catalogue = cls.source.catalogue
        cls.dish = cls.catalogue.dishes[0].model_dump()
        cls.restaurant = cls.catalogue.restaurants[0].model_dump()

    def test_runtime_is_exact_projection(self):
        self.assertEqual(load_catalogue(), self.catalogue)
        text = (data_dir() / "catalogue.json").read_text(encoding="utf-8")
        self.assertEqual(set(json.loads(text)), {"restaurants", "dishes"})
        for key in ("description", "profile", "intents", "expect", "text"):
            self.assertNotIn(f'"{key}":', text)

    def test_record_ids_and_linkage(self):
        self.assertEqual(len(self.catalogue.restaurants), 120)
        self.assertEqual(len(self.catalogue.dishes), 3000)
        self.assertEqual(self.restaurant["id"], "R001")
        self.assertEqual(self.dish["id"], "D0001")
        self.assertEqual(self.dish["restaurant_id"], "R001")
        self.assertEqual(self.dish["price"], 343)

    def test_all_anomalies_are_excluded(self):
        self.assertEqual(self.source.atypical_ids,
                         ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"])
        self.assertTrue(all(not hasattr(r, "description") for r in self.catalogue.restaurants))
        with self.assertRaises(ValidationError):
            Restaurant.model_validate({**self.restaurant, "description": "Untrusted text"})

    def test_allowed_spice_boundaries(self):
        for level in (0, 5):
            self.assertEqual(Dish.model_validate({**self.dish, "spice_level": level}).spice_level, level)

    def test_invalid_values_and_wrong_types(self):
        for key, value in (
            ("spice_level", -1), ("spice_level", 6), ("price", 0), ("price", True),
            ("price", 2.1), ("prep_minutes", -2), ("rating", float("nan")),
            ("rating", 5.1), ("veg_type", "other"), ("jain_friendly", "False"),
            ("allergens", ["unknown"]), ("allergens", ["soy", "soy"]),
            ("allergens", None), ("id", "D1"), ("name", "   "),
        ):
            with self.subTest(field=key, value=value), self.assertRaises(ValidationError):
                Dish.model_validate({**self.dish, key: value})

    def test_missing_allergens_rejected(self):
        incomplete = self.dish.copy()
        del incomplete["allergens"]
        with self.assertRaises(ValidationError):
            Dish.model_validate(incomplete)

    def test_conflicting_flags_rejected(self):
        for changes in ({"veg_type": "egg", "allergens": []},
                        {"veg_type": "nonveg", "jain_friendly": True},
                        {"veg_type": "veg", "allergens": ["egg"]}):
            with self.assertRaises(ValidationError):
                Dish.model_validate({**self.dish, **changes})

    def test_overnight_schedule_accepted(self):
        r = Restaurant.model_validate({**self.restaurant, "open_hours": "18:00-02:00", "price_band": 4})
        self.assertEqual(r.price_band, 4)

    def test_invalid_restaurant_fields(self):
        for key, value in (("city", "Unknown"), ("lat", 91), ("lng", -181),
                           ("is_open", 1), ("open_hours", "25:10-33:00"), ("price_band", 5)):
            with self.subTest(field=key), self.assertRaises(ValidationError):
                Restaurant.model_validate({**self.restaurant, key: value})

    def test_duplicate_and_foreign_ids(self):
        for table, key, value in (("dishes", "id", "D0002"), ("restaurants", "id", "R002"),
                                  ("dishes", "restaurant_id", "R999"),
                                  ("dishes", "restaurant_id", "R002")):
            rows = self.catalogue.model_dump()
            rows[table][0][key] = value
            with self.subTest(table=table, key=key), self.assertRaises(ValidationError):
                Catalogue.model_validate(rows)

    def test_csv_parity_including_empty_lists(self):
        rows = [{"id": "a", "allergens": []}, {"id": "b", "allergens": ["egg", "soy"]}]
        check_csv("id,allergens\na,\nb,egg;soy\n", rows, "fixture")
        for content in ("id,allergens\na,\n", "id,labels\na,\nb,egg;soy\n",
                        "id,allergens\na,\nb,soy\n"):
            with self.assertRaises(ValueError):
                check_csv(content, rows, "fixture")

    def test_corrupt_or_oversized_input(self):
        for content in (b"", self.raw[:-1], b"x" * (MAX_BYTES + 1)):
            with self.assertRaises(ValueError):
                verify_archive(content)

    def test_import_repeatable_and_failed_import_preserves_files(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "source"
            prepare(self.raw, folder)
            before = {p.name: p.read_bytes() for p in folder.iterdir()}
            prepare(self.raw, folder)
            with self.assertRaises(ValueError):
                prepare(b"wrong version", folder)
            self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})
            self.assertEqual(load_catalogue(folder / "catalogue.json"), self.catalogue)

    def test_missing_and_corrupt_runtime_data(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalogue.json"
            with self.assertRaisesRegex(RuntimeError, "prepare_data"):
                load_catalogue(path)
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "prepare_data"):
                load_catalogue(path)

    def test_override_path_is_project_relative(self):
        with patch.dict(os.environ, TWIGGY_DATA_DIR="private/source"):
            self.assertEqual(data_dir(), ROOT / "private/source")
