"""Fixed cases for the single-task suggestion: which one person should do this task?

General cases take one task from each planning scenario and have no expected answer; they are scored on numbers.
Hard cases are written by hand, each with one expected person decided before any model call.
"""
import random
from typing import NamedTuple

from app.api.routes.assignee import AssigneeRequest
from evaluation.metrics import skill_fit
from evaluation.scenarios import SEED, WORK, build_scenarios

GROUPS = {
    "kinh nghiệm": "Kỹ năng và tải như nhau, một người từng làm việc tương tự",
    "mô tả": "Mô tả task cần thêm một kỹ năng không nằm trong danh sách yêu cầu",
    "kiểm soát": "Chỉ cần số liệu là chọn được, công thức vốn đã làm đúng",
}


class Case(NamedTuple):
    id: str
    group: str  # a key of GROUPS, or "chung" for general cases
    request: AssigneeRequest
    expected: str | None  # handle of the right person


def rule_score(request: AssigneeRequest, candidate) -> float:
    """The formula in recommendation.service.ts, which is still the production fallback."""
    workload = max(0.0, 1 - candidate.overload.hours / max(request.task.hours, 1))
    return round(0.7 * candidate.skillFit + 0.2 * workload + 0.1 * max(0.0, 1 - candidate.overdueTasks / 5), 4)


def _case(case_id: str, group: str, task: dict, people: list[dict], expected: str | None = None) -> Case:
    """Orders people as production does: best formula score first. `people` keeps its order within ties."""
    names = [p.pop("name") for p in people]
    draft = AssigneeRequest.model_validate({"task": task, "candidates": [{"id": f"M{i + 1}", **p} for i, p in enumerate(people)]})
    order = sorted(range(len(people)), key=lambda i: -rule_score(draft, draft.candidates[i]))
    request = AssigneeRequest.model_validate({"task": task, "candidates": [{"id": f"M{n + 1}", **people[i]} for n, i in enumerate(order)]})
    return Case(case_id, group, request, f"M{order.index(names.index(expected)) + 1}" if expected else None)


def _general_case(scenario_id: str, task, members) -> Case | None:
    rng = random.Random(f"{SEED}-{task.id}")
    people = []
    for member in members:
        if (fit := skill_fit(task, member)) == 0:
            continue
        over = [max(0.0, member.dailyLoad[d] + task.allocation.hoursPerDay - member.weeklyHours / 5) for d in task.allocation.days]
        skills = {s.name for s in member.skills}
        similar = [title for title, needed in WORK if title != task.title and set(needed) & skills]
        people.append({
            "name": member.id, "weeklyHours": member.weeklyHours, "skillFit": round(fit, 4),
            "skills": [{"name": s.name, "level": s.level} for s in member.skills],
            "openTasks": member.openTasks, "overdueTasks": rng.choice([0, 0, 0, 1, 2]),
            "overload": {"days": sum(h > 1e-8 for h in over), "hours": round(sum(over), 2)},
            "recentTasks": rng.sample(similar, min(2, len(similar))),
        })
    if len(people) < 3:
        return None
    return _case(f"G{scenario_id[1:]}", "chung", {
        "title": task.title, "priority": task.priority, "hours": task.hours, "startDate": task.startDate,
        "dueDate": task.dueDate, "requiredSkills": [{"name": s.name, "level": s.level} for s in task.requiredSkills],
    }, people)


def _lead(case: Case) -> float:
    """How far the formula's first choice is ahead of its second."""
    first, second = [rule_score(case.request, c) for c in case.request.candidates[:2]]
    return first - second


def _general_cases() -> list[Case]:
    """From each scenario, the task with at least three possible people and the closest call at the top."""
    return [min(filter(None, (_general_case(scenario_id, t, scenario.members) for t in scenario.tasks)), key=_lead)
            for scenario_id, _, scenario in build_scenarios()]


def _person(name: str, skills: dict[str, int], fit: float = 1, over: tuple[int, float] = (0, 0), overdue: int = 0,
            recent: tuple[str, ...] = ()) -> dict:
    return {"name": name, "weeklyHours": 40, "skills": [{"name": s, "level": v} for s, v in skills.items()], "skillFit": fit,
            "openTasks": 2, "overdueTasks": overdue, "overload": {"days": over[0], "hours": over[1]}, "recentTasks": list(recent)}


def _task(title: str, skill: str, description: str = "") -> dict:
    return {"title": title, "description": description, "priority": "medium", "hours": 12, "startDate": "2027-01-04",
            "dueDate": "2027-01-07", "requiredSkills": [{"name": skill, "level": 3}]}


def _hard_cases() -> list[Case]:
    # "right" is always written last, so in a formula tie the model sees that person last.
    p = _person
    return [
        _case("E1", "kinh nghiệm", _task("Fix failed checkout payments", "NestJS"), [
            p("a", {"NestJS": 4}, recent=("Create user profile endpoint", "Add audit log")),
            p("b", {"NestJS": 4}, recent=("Build file upload API", "Send welcome emails")),
            p("right", {"NestJS": 4}, recent=("Integrate card payment gateway", "Handle refund webhooks"))], "right"),
        _case("E2", "kinh nghiệm", _task("Speed up the monthly revenue report", "SQL"), [
            p("a", {"SQL": 4}, recent=("Import employee list", "Clean duplicate addresses")),
            p("b", {"SQL": 4}, recent=("Add product category table", "Back up staging data")),
            p("right", {"SQL": 4}, recent=("Optimize quarterly sales queries", "Add indexes for finance reports"))], "right"),
        _case("E3", "kinh nghiệm", _task("Add drag and drop to the schedule page", "React"), [
            p("a", {"React": 4}, recent=("Build login form", "Show order history")),
            p("b", {"React": 4}, recent=("Add dark mode", "Translate menu labels")),
            p("right", {"React": 4}, recent=("Reorder kanban cards by dragging", "Make calendar events resizable"))], "right"),
        _case("E4", "kinh nghiệm", _task("Automate regression tests for sign-in", "Testing"), [
            p("a", {"Testing": 4}, recent=("Test product import by hand", "Write release checklist")),
            p("b", {"Testing": 4}, recent=("Load test the search API", "Check invoice totals")),
            p("right", {"Testing": 4}, recent=("Automate password reset tests", "Add browser tests for sign-up"))], "right"),
        _case("D1", "mô tả", _task("Improve the registration page", "React",
                                   "Customers who use a screen reader cannot finish the form. It must work with keyboard only and meet WCAG AA."), [
            p("a", {"React": 4, "Docker": 4}), p("b", {"React": 4, "SQL": 4}), p("right", {"React": 4, "Accessibility": 4})], "right"),
        _case("D2", "mô tả", _task("Build the nightly export job", "Python",
                                   "The script is simple. Most of the work is packaging it and scheduling it on our Kubernetes cluster."), [
            p("a", {"Python": 4, "React": 4}), p("b", {"Python": 4, "Figma": 4}), p("right", {"Python": 4, "Kubernetes": 4})], "right"),
        _case("D3", "mô tả", _task("Show new messages instantly", "NestJS",
                                   "Users must see a message without refreshing, so the server has to push it over a WebSocket connection."), [
            p("a", {"NestJS": 4, "Java": 4}), p("b", {"NestJS": 4, "CSS": 4}), p("right", {"NestJS": 4, "WebSocket": 4})], "right"),
        _case("D4", "mô tả", _task("Customer list page is slow", "React",
                                   "Profiling shows the page itself is fast. Nearly all the time is spent in one PostgreSQL query without an index."), [
            p("a", {"React": 4, "Figma": 4}), p("b", {"React": 4, "UI design": 4}), p("right", {"React": 4, "PostgreSQL": 4})], "right"),
        _case("C1", "kiểm soát", _task("Create the coupon endpoint", "NestJS"), [
            p("a", {"NestJS": 4}, over=(4, 12)), p("b", {"NestJS": 4}, over=(3, 8)), p("right", {"NestJS": 4})], "right"),
        _case("C2", "kiểm soát", _task("Build the product filter", "React"), [
            p("a", {"React": 1}, fit=0.3333), p("b", {"React": 1}, fit=0.3333), p("right", {"React": 4}, over=(1, 1))], "right"),
        _case("C3", "kiểm soát", _task("Fix failed bank transfers", "NestJS"), [
            p("a", {"NestJS": 4}, over=(4, 12), recent=("Integrate bank transfer API",)),
            p("b", {"NestJS": 4}, over=(4, 10), recent=("Reconcile bank payments",)),
            p("right", {"NestJS": 4}, recent=("Create user profile endpoint",))], "right"),
        _case("C4", "kiểm soát", _task("Write order export queries", "SQL"), [
            p("a", {"SQL": 4}, overdue=4), p("b", {"SQL": 4}, overdue=3), p("right", {"SQL": 4})], "right"),
    ]


def build_cases() -> list[Case]:
    return _general_cases() + _hard_cases()
