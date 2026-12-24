"""Scores a plan. Written apart from the planner's own math so the planner does not grade itself."""
from app.schemas.sprint_plan import PlanMember, PlanTask, SprintPlanRequest

Plan = dict[str, str | None]  # task id -> member id, or None when left unassigned


def skill_fit(task: PlanTask, member: PlanMember) -> float:
    levels = {s.skillId: s.level for s in member.skills}
    return sum(min(1.0, levels.get(r.skillId, 0) / r.level) for r in task.requiredSkills) / len(task.requiredSkills)


def score(request: SprintPlanRequest, plan: Plan) -> dict[str, float]:
    """Overload counts only what the plan adds on top of the work people already had."""
    members = {m.id: m for m in request.members}
    if set(plan) != {t.id for t in request.tasks}:
        raise ValueError("The plan must cover every task exactly once")
    fits, extra = [], {m.id: dict.fromkeys(m.dailyLoad, 0.0) for m in request.members}
    for task in request.tasks:
        if (member_id := plan[task.id]) is None:
            continue
        fits.append(skill_fit(task, members[member_id]))
        for day in task.allocation.days:
            extra[member_id][day] += task.allocation.hoursPerDay
    hours, days = 0.0, 0
    for member in request.members:
        capacity = member.weeklyHours / 5
        for day, before in member.dailyLoad.items():
            after = before + extra[member.id][day]
            hours += max(0.0, after - capacity) - max(0.0, before - capacity)
            days += after > capacity + 1e-6 and before <= capacity + 1e-6
    possible = sum(any(skill_fit(t, m) > 0 for m in request.members) for t in request.tasks)
    return {
        "skillFit": sum(fits) / len(fits) if fits else 0.0,
        "overloadHours": hours,
        "overloadDays": days,
        "assigned": len(fits),
        "tasks": len(request.tasks),
        "possible": possible,  # tasks at least one member has some skill for
        "weakFits": sum(f < 0.5 for f in fits),
    }
