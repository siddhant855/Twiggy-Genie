import unittest
from scripts.evaluate import summarize, usd


class Evaluation(unittest.TestCase):
    def test_denominator_and_unknown_cost(self):
        sample={"template":1,"success":True,"latency_ms":15,"cost_usd":0,
                "violations":0,"tool_calls":4,"outcome":"preview","mode":"local"}
        summary=summarize([sample,{**sample,"success":False,"latency_ms":30,"cost_usd":None,
                                   "outcome":"error","tool_calls":0}])
        self.assertEqual(summary["success_pct"],50)
        self.assertEqual(summary["errors"],1)
        self.assertEqual(summary["mean_observed_tool_calls"],2)
        self.assertIsNone(summary["estimated_groq_usd"])
        self.assertEqual(summary["p95_latency_ms"],30)
        self.assertEqual(usd({"attempted":False}),0)
