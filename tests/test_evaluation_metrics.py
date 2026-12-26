import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from evaluate import collect, score, tool_scores


class MetricsTests(unittest.TestCase):
    def test_extra_tool_lowers_precision_and_exact_match(self):
        m = tool_scores(["logs"], ["logs", "logs", "db"])
        self.assertEqual((m["tool_precision"], m["tool_recall"]), (0.5, 1))
        self.assertAlmostEqual(m["tool_f1"], 2 / 3)
        self.assertEqual(m["extra_tools"], ["db"])
        self.assertFalse(m["tool_exact_match"])

    def test_no_tool_and_missing_tool(self):
        self.assertEqual(tool_scores([], [])["tool_f1"], 1)
        self.assertEqual(tool_scores([], ["db"])["tool_recall"], 0)
        self.assertEqual(tool_scores(["db"], [])["missing_tools"], ["db"])

    def test_partial_run_uses_every_scheduled_case(self):
        cases = [{"id": i, "expected_tools": ["logs"]} for i in range(4)]
        rows = [{"id": 2, "status": "COMPLETED", "actual_tools": ["logs"], "kw_ok": 1, "duration_ms": 12},
                {"id": 3, "status": "WAITING_APPROVAL"}, {"id": 0, "status": "ERROR"}]
        report = score(cases, rows)
        self.assertEqual(report["tool_exact_match"], 0.25)
        self.assertEqual(report["keyword_hit_rate"], 0.25)
        self.assertEqual(report["error_cases"], 3)
        self.assertEqual(report["avg_duration_ms"], 12)
        self.assertEqual(report["details"][1]["status"], "MISSING")

    def test_duplicate_or_unknown_ids_are_rejected(self):
        cases = [{"id": 1}]
        for rows in [[{"id": 1}] * 2, [{"id": 2}]]:
            with self.assertRaises(ValueError):
                score(cases, rows)

    def test_login_failure_retains_all_cases_without_leaking_response(self):
        client = Mock()
        client.post.side_effect = TimeoutError("private response")
        cases = [{"id": 1}, {"id": 2}]
        report = score(cases, collect(client, cases))
        self.assertNotIn("private response", str(report))
        self.assertEqual(report["error_cases"], 2)
        self.assertIsNone(report["avg_duration_ms"])

    def test_historical_report_matches_suite(self):
        def load(name):
            return json.loads(Path(__file__).with_name(name).read_text(encoding="utf-8"))
        old = load("eval_report.json")
        r = score(load("test_cases.json"), old["details"])
        self.assertEqual(r["completed_cases"], 32)
        self.assertEqual(round(r["tool_recall"], 3), old["tool_selection_accuracy"])
        self.assertLess(r["tool_exact_match"], r["tool_recall"])
