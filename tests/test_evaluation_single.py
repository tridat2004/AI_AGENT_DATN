import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluation import single
from evaluation.single_cases import build_cases


class SingleTaskEvaluationTests(unittest.TestCase):
    def test_cases_are_fixed_and_offer_a_choice(self):
        cases = build_cases()
        self.assertEqual(cases, build_cases())
        self.assertEqual(len({c.id for c in cases}), 24)
        self.assertTrue(all(len(c.request.candidates) >= 2 for c in cases))

    def test_hard_cases_match_their_group(self):
        for case in (c for c in build_cases() if c.expected):
            picks = single.rule_picks(case.request)
            with self.subTest(case.id):
                # Controls are solvable by the formula alone; in the others it can only guess between three equals.
                self.assertEqual(picks, [case.expected] if case.group == "kiểm soát" else ["M1", "M2", "M3"])

    def test_dominated_means_worse_with_no_upside(self):
        by_id = {c.id: c.request for c in build_cases()}
        self.assertTrue(single.is_dominated(by_id["C1"], "M3"))
        self.assertFalse(single.is_dominated(by_id["C1"], "M1"))
        self.assertFalse(single.is_dominated(by_id["C2"], "M2"))  # weaker skills, but no overload
        self.assertFalse(single.is_dominated(by_id["E1"], "M2"))  # equal facts

    def test_report_scores_runs_and_refuses_partial_data(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(single, "RUNS", Path(folder) / "runs.jsonl"):
            with self.assertRaises(SystemExit):
                single.build_report()
            rows = [dict(case=c.id, repeat=n, model="m", seconds=1, picks=[dict(id=c.expected or "M1")])
                    for c in build_cases() for n in (1, 2, 3)]
            single.RUNS.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            report = single.build_report()
        self.assertEqual(report.count("100% (12/12 lượt)"), 3)
        self.assertIn("cả 3 lần: 24/24 task", report)


if __name__ == "__main__":
    unittest.main()
