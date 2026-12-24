import unittest
from app.planner import Plan, interpret


class Planner(unittest.TestCase):
    def test_full_request(self):
        text = "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian"
        intent = interpret(text)
        self.assertEqual((intent.max_total, intent.max_eta_minutes, intent.diet), (299, 30, "veg"))
        self.assertEqual(intent.allergens, ["peanut"])
        self.assertEqual(intent.min_spice, 4)

    def test_hinglish(self):
        intent = interpret("Do dosa, ₹400 ke andar, bina moongfali")
        self.assertEqual((intent.quantity, intent.max_total, intent.allergens), (2,400,["peanut"]))

    def test_rupee_spellings(self):
        for word in ("rupay", "rupaye", "rupai", "rupya", "rupees", "Rs.", "rupayein"):
            plan = interpret(f"Add D0001 100 {word} ke andar")
            self.assertEqual((plan.query, plan.quantity, plan.max_total), ("D0001", 1, 100))
        self.assertEqual(interpret("100 rupay ke andar dosa").quantity, 1)
        self.assertEqual(interpret("dosa 100 rupay se kam").max_total, 99)
        self.assertEqual(interpret("mujhe kuchh spicy khana hai 300 rupay ke andar").max_total, 300)

    def test_additional_suggestions(self):
        from app.planner import simple_plan
        for message in ("iske sath Kuchh aur suggest karo", "Ek Aur item suggest karo"):
            self.assertEqual(simple_plan(message).action, "browse")

    def test_multi_turn(self):
        self.assertEqual(interpret("make it two").quantity, 2)
        self.assertEqual(interpret("make it two").action, "set")
        x = interpret("swap the paneer for something less spicy")
        self.assertEqual((x.action,x.target,x.query),("swap","paneer",""))

    def test_llm_cannot_relax(self):
        proposal = Plan(action="find", diet="nonveg", max_total=600)
        x = interpret("jain food under 200 without dairy", proposal)
        self.assertEqual((x.diet, x.max_total, x.allergens), ("jain",199,["dairy"]))

    def test_conflict_language(self):
        from app.planner import conflict_message, Limits
        limits = Limits(diet="veg", allergens=["peanut"])
        for text in ("no peanuts, vegetarian", "peanut-free lunch", "without chicken", "remove chicken biryani",
                     "swap chicken for paneer", "I have a peanut allergy"):
            self.assertEqual(conflict_message(text, limits), "", text)
        self.assertIn("peanut", conflict_message("add peanuts", limits))
        self.assertIn("vegetarian", conflict_message("order chicken biryani", limits))
        self.assertEqual(conflict_message("order chicken biryani", Limits()), "")

    def test_explicit_servings(self):
        from app.planner import simple_plan
        for text, dish, count in (("chicken biryani for two","chicken biryani",2),
                                  ("Order 3 masala dosas","masala dosa",3),
                                  ("get me two paneer rolls",None,None)):
            plan = simple_plan(text)
            if dish is None:
                self.assertIsNone(plan)
            else:
                self.assertEqual((plan.query, plan.quantity, plan.cuisine), (dish, count, ""))

    def test_meal_without_literal_query(self):
        from app.planner import simple_plan
        plan = simple_plan("Get me a light Jain lunch")
        self.assertEqual((plan.diet, plan.query, plan.cuisine), ("jain","",""))
        for text in ("two dosas under 200", "vegetarian lunch without dairy",
                     "chicken biryani for two no peanuts", "swap paneer for two dosas"):
            self.assertIsNone(simple_plan(text))

    def test_compact_allergen_lists(self):
        from app.planner import requests, unsupported_exclusion
        prompt = "Add D0010, no peanuts,soy,gluten,tree nuts,shellfish,dairy and egg"
        self.assertFalse(unsupported_exclusion(prompt))
        self.assertEqual(set(requests(prompt).allergens),
                         {"peanut","soy","gluten","tree_nut","shellfish","dairy","egg"})
        self.assertEqual(interpret("No peanuts,soy, add D0010", Plan(action="find")).allergens, ["peanut","soy"])
        self.assertEqual(requests("avoid nuts").allergens, ["peanut","tree_nut"])
        self.assertEqual(requests("no tree nuts").allergens, ["tree_nut"])
        self.assertEqual(requests("peanut-free and no milk").allergens, ["dairy","peanut"])

    def test_unknown_mixed_allergy(self):
        from app.planner import unsupported_exclusion
        for t in ("allergic to dairy and strawberries", "no peanuts, strawberries",
                  "avoid coconut", "chilli-free", "without eggs or celery"):
            self.assertTrue(unsupported_exclusion(t), t)
        for t in ("no peanuts, I'm vegetarian", "no nuts, within 30 minutes", "without egg and dairy",
                  "no peanuts, under ₹300", "no more than ₹150", "gluten free"):
            self.assertFalse(unsupported_exclusion(t), t)

    def test_negated_action(self):
        from app.planner import negated_action
        for t in ("don't add D0010", "Do not order paneer", "Don’t remove it", "add mat karna"):
            self.assertTrue(negated_action(t))
            self.assertEqual(interpret(t, Plan(action="find")).action, "clarify")

    def test_strict_eta_and_grouped_price(self):
        intent = interpret("spicy food under ₹1,000,under 30 minutes")
        self.assertEqual((intent.max_total, intent.max_eta_minutes), (999,29))
        self.assertEqual(interpret("veg budget is 250, within 30 minutes").max_total, 250)
        self.assertEqual(interpret("spicy under 300,under 30 mins").max_eta_minutes,29)
        compact = interpret("spicy under ₹300,30 mins")
        self.assertEqual((compact.max_total, compact.max_eta_minutes), (299,30))

    def test_swap_by_id(self):
        x = interpret("swap D0001 for D0003")
        self.assertEqual((x.action, x.target, x.query), ("swap", "d0001", "D0003"))
