"""The assignment methods being compared. Each returns {task id: member id or None}."""
from app.schemas.sprint_plan import SprintPlanRequest
from app.services.sprint_agent.workspace import SprintWorkspace
from evaluation.metrics import Plan, skill_fit


def skill_only(request: SprintPlanRequest) -> Plan:
    """Simulates a manager who knows everyone's skills but cannot see their load on other projects.

    Picks the best skill fit; ties go to whoever has fewest tasks in this plan. It is a stand-in,
    not a measurement of real people.
    """
    given = {m.id: 0 for m in request.members}
    plan: Plan = {}
    for task in request.tasks:
        best = max(request.members, key=lambda m: (skill_fit(task, m), -given[m.id]))
        plan[task.id] = best.id if skill_fit(task, best) > 0 else None
        if plan[task.id]:
            given[best.id] += 1
    return plan


def greedy(request: SprintPlanRequest) -> Plan:
    """The production fallback: one task at a time, best score without overload first."""
    assignments, _ = SprintWorkspace(request).greedy_plan()
    return {a.taskId: a.userId for a in assignments}
