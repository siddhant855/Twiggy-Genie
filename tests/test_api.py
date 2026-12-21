import csv
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from app.catalogue import ROOT
from app.main import create_app


class CatalogueAPI(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = create_app()
        await self.enterAsyncContext(self.app.router.lifespan_context(self.app))
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test"
        ))

    async def test_health_and_schema(self):
        self.assertEqual((await self.client.get("/health")).json()["status"], "ok")
        schema = (await self.client.get("/openapi.json")).json()
        self.assertIn("/api/catalogue/summary", schema["paths"])
        self.assertIn("Summary", schema["components"]["schemas"])

    async def test_global_aggregates(self):
        data = (await self.client.get("/api/catalogue/summary")).json()
        self.assertEqual((data["restaurants"], data["open_restaurants"], data["dishes"]),
                         (120, 111, 3000))
        self.assertEqual((data["median_price"], data["median_prep"]), (277, 18))
        self.assertEqual(data["veg_type"], {"veg": 2032, "egg": 193, "nonveg": 775})
        self.assertEqual(data["spice_levels"]["0"], 430)
        self.assertEqual(data["allergens"]["peanut"], 372)
        self.assertEqual(data["no_listed_allergens"], 875)

    async def test_all_city_scopes(self):
        cities = (await self.client.get("/api/catalogue/cities")).json()
        self.assertEqual(cities, ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"])
        for flag, expected in (("true", 2775), ("false", 3000)):
            total = 0
            for city in cities:
                query = f"/api/catalogue/cities/{city.lower()}?open_only={flag}"
                data = (await self.client.get(query)).json()
                self.assertEqual(data["scope"], city)
                self.assertEqual(data["dishes"], sum(data["veg_type"].values()))
                self.assertEqual(data["dishes"], sum(data["spice_levels"].values()))
                self.assertEqual(data["restaurants"] * 25, data["dishes"])
                self.assertEqual(data["open_only"], flag == "true")
                if flag == "true":
                    self.assertEqual(data["open_restaurants"], data["restaurants"])
                total += data["dishes"]
            self.assertEqual(total, expected)
            overall = await self.client.get(f"/api/catalogue/summary?open_only={flag}")
            self.assertEqual(overall.json()["dishes"], total)

    async def test_unknown_scope_and_malformed_filter(self):
        self.assertEqual((await self.client.get("/api/catalogue/cities/Goa")).status_code, 404)
        self.assertEqual((await self.client.get("/api/catalogue/summary?open_only=maybe")).status_code, 422)

    async def test_export_matches_audit(self):
        response = await self.client.get("/api/catalogue/cities.csv")
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertTrue(response.headers["content-type"].startswith("text/csv"))
        self.assertEqual(response.content, (ROOT / "reports/cities.csv").read_bytes())
        rows = list(csv.DictReader(io.StringIO(response.text)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum(int(r["open_dishes"]) for r in rows), 2775)

    async def test_report_assets(self):
        for path in ("/", "/catalogue", "/static/report.css", "/static/report.js"):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertGreater(len(response.content), 100)
        self.assertIn("Catalogue overview", (await self.client.get("/catalogue")).text)

    async def test_no_private_files_or_mutations(self):
        for path in ("/data/catalogue.json", "/data/twiggy_genie_v1.zip", "/intents.json",
                     "/static/%2e%2e/data/catalogue.json", "/.env"):
            self.assertEqual((await self.client.get(path)).status_code, 404)
        self.assertEqual((await self.client.post("/api/catalogue/summary")).status_code, 405)

    async def test_startup_rejects_unprepared_runtime(self):
        with TemporaryDirectory() as tmp:
            other = create_app(Path(tmp) / "missing")
            with self.assertRaisesRegex(RuntimeError, "prepare_data"):
                await self.enterAsyncContext(other.router.lifespan_context(other))
