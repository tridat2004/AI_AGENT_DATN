import tempfile
import unittest
from pathlib import Path

from app.schemas.sprint_plan import SprintPlanRequest
from app.services.sprint_agent.workspace import SprintWorkspace
from evaluation.manual import read_sheet, write_sheet
from evaluation.methods import greedy, skill_only
from evaluation.metrics import score
from evaluation.scenarios import build_scenarios

DAYS = ["2027-01-04", "2027-01-05"]


def small() -> SprintPlanRequest:
    sql = dict(skillId="sql", name="SQL")
    return SprintPlanRequest.model_validate(dict(
        projectName="P", startDate=DAYS[0], endDate=DAYS[1],
        tasks=[dict(id="t1", code="P-1", title="Query", hours=8, allocation=dict(days=DAYS, hoursPerDay=4), requiredSkills=[{**sql, "level": 4}]),
               dict(id="t2", code="P-2", title="Spark job", hours=2, allocation=dict(days=DAYS[:1], hoursPerDay=2),
                    requiredSkills=[dict(skillId="spark", name="Spark", level=3)])],
        members=[dict(id="busy", fullName="Busy", weeklyHours=40, skills=[{**sql, "level": 4}], dailyLoad={DAYS[0]: 6, DAYS[1]: 9}),
                 dict(id="free", fullName="Free", weeklyHours=40, skills=[{**sql, "level": 3}], dailyLoad={DAYS[0]: 0, DAYS[1]: 0})]))


class MetricsTests(unittest.TestCase):
    def test_counts_only_the_overload_the_plan_adds(self):
        result = score(small(), {"t1": "busy", "t2": None})
        # Day 1: 6+4=10 of 8h adds 2h and a new day. Day 2 was already 1h over; 13h adds 4h but no new day.
        self.assertAlmostEqual(result["overloadHours"], 6)
        self.assertEqual((result["overloadDays"], result["skillFit"], result["assigned"], result["possible"]), (1, 1.0, 1, 1))

    def test_plan_must_cover_every_task(self):
        with self.assertRaises(ValueError):
            score(small(), {"t1": "busy"})

    def test_agrees_with_the_planner_math_on_every_scenario(self):
        for scenario_id, _, request in build_scenarios():
            workspace, plan = SprintWorkspace(request), greedy(request)
            added = 0.0
            for member in request.members:
                own = [t for t in request.tasks if plan[t.id] == member.id]
                added += workspace.load(member, own).excess_hours - workspace.load(member, []).excess_hours
            self.assertAlmostEqual(score(request, plan)["overloadHours"], added, delta=0.5, msg=scenario_id)


class MethodTests(unittest.TestCase):
    def test_skill_only_ignores_load_and_greedy_does_not(self):
        self.assertEqual(skill_only(small()), {"t1": "busy", "t2": None})
        self.assertEqual(greedy(small()), {"t1": "free", "t2": None})


class ScenarioTests(unittest.TestCase):
    def test_scenarios_are_reproducible(self):
        first, second = build_scenarios(), build_scenarios()
        self.assertEqual([r.model_dump() for *_, r in first], [r.model_dump() for *_, r in second])
        self.assertEqual(len(first), 12)


class ManualSheetTests(unittest.TestCase):
    def test_blank_filled_and_misspelled_sheets(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "S01.csv"
            write_sheet(Path(folder), "S01", _with_two_weeks())
            self.assertIsNone(read_sheet(path, small()))
            path.write_text("task,person\nP-1,free\nP-2,\n", encoding="utf-8")
            self.assertEqual(read_sheet(path, small()), {"t1": "free", "t2": None})
            path.write_text("task,person\nP-1,Nobody\nP-2,\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unknown person"):
                read_sheet(path, small())


def _with_two_weeks() -> SprintPlanRequest:
    request = small()
    for member in request.members:
        member.dailyLoad = {f"d{i}": 1.0 for i in range(10)}
    return request


if __name__ == "__main__":
    unittest.main()
