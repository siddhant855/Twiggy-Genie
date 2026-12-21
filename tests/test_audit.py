import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from app.catalogue import ROOT, data_dir
from app.insights import summaries
from scripts.audit import analyze, generate
from scripts.source import read_bounded, verify_archive


class AuditChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = verify_archive(read_bounded(data_dir() / "twiggy_genie_v1.zip"))
        cls.audit = analyze(cls.source, summaries(cls.source.catalogue))

    def test_intent_coverage(self):
        intents = self.audit["intents"]
        self.assertEqual(intents["count"], 40)
        self.assertEqual(intents["distinct_texts"], 13)
        self.assertEqual(intents["explicit_profile_budgets"], 1)
        self.assertEqual(intents["outcome_counts"]["no_allergen"], 27)

    def test_numeric_and_duplicate_checks(self):
        dishes = self.audit["dishes"]
        self.assertEqual(dishes["numeric"]["price"]["iqr_outliers"], 121)
        self.assertEqual(dishes["repeated_names_in_restaurant"], 739)
        self.assertEqual(dishes["duplicate_groups_ignoring_id"],
                         [["D0763", "D0774"], ["D2284", "D2286"]])
        self.assertAlmostEqual(dishes["pearson"]["prep_minutes_vs_price"], 0.00863)

    def test_regenerated_reports_match_repository(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(self.source, root)
            files = [p for p in root.rglob("*") if p.is_file()]
            self.assertEqual(len(files), 6)
            for path in files:
                self.assertEqual(path.read_bytes(), (ROOT / path.relative_to(root)).read_bytes())
                if path.suffix == ".svg":
                    self.assertTrue(ElementTree.parse(path).getroot().tag.endswith("svg"))

    def test_no_intent_text_or_description_in_report(self):
        text = json.dumps(self.audit)
        for intent in self.source.intents:
            self.assertNotIn(intent.text, text)
        self.assertNotIn("cooked fresh", text)

    def test_standalone_includes_only_aggregate_views(self):
        from scripts.standalone import render
        page = render(self.source.catalogue)
        self.assertNotIn('<script src=', page)
        self.assertNotIn('href="/', page)
        self.assertIn('href="data:text/csv', page)
        snapshot = json.loads(page.split('id="snapshot">')[1].split('</script>')[0])
        self.assertEqual(len(snapshot["cities"]), 6)
        self.assertEqual(len(snapshot["views"]), 7)
        self.assertEqual(snapshot["views"][""]["all"]["dishes"], 3000)
        self.assertEqual(snapshot["views"]["Pune"]["open"]["dishes"], 475)
        for field in ('"description"', '"restaurant_id"', '"expect"', '"profile"'):
            self.assertNotIn(field, page)
