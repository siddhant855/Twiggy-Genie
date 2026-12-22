import unittest

from pydantic import ValidationError

from app.catalogue import load_catalogue
from app.commerce import state_at
from app.models import Denied, Edit, Limits, Profile
from app.policy import combine, distance, permitted


class Policy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dishes = load_catalogue().dishes

    def test_diet_matrix_every_dish(self):
        for diet in ["veg", "jain", "eggetarian", "nonveg"]:
            limits = Limits(diet=diet)
            for dish in self.dishes:
                ok = {"veg": dish.veg_type == "veg", "jain": dish.jain_friendly,
                      "eggetarian": dish.veg_type != "nonveg", "nonveg": True}[diet]
                if ok:
                    permitted(dish, limits)
                else:
                    with self.assertRaises(Denied):
                        permitted(dish, limits)

    def test_exclusions(self):
        for dish in self.dishes:
            for tag in dish.allergens:
                with self.assertRaises(Denied):
                    permitted(dish, Limits(allergens=[tag]))

    def test_profile_cannot_be_relaxed(self):
        p = Profile(city="Pune", diet="jain", allergens=["peanuts"])
        merged = combine(p, Limits(diet="nonveg", allergens=["milk"], max_total=301), Limits(max_total=300))
        self.assertEqual((merged.diet, merged.allergens, merged.max_total), ("jain", ["dairy","peanut"], 300))

    def test_unknown_and_wrong_quantity(self):
        with self.assertRaises(ValidationError):
            Limits(allergens=["unknown"])
        for q in (0, -1, True, 1.5, 101):
            with self.assertRaises(ValidationError):
                Edit(dish_id="D0001", quantity=q)

    def test_coordinates_and_lifecycle(self):
        self.assertEqual(distance(1, 2, 1, 2), 0)
        self.assertAlmostEqual(distance(0, 0, 0, 1), 111.195, places=2)
        self.assertEqual([state_at(x, 10) for x in (0, 9, 10, 20, 30, 40, 100)],
                         ["PLACED","PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED","DELIVERED"])
