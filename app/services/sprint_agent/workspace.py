"""Deterministic, read-only tools the sprint agent can call.

Everything here is plain Python over the snapshot the core API sent: the model
decides *what* to look at and *which* plan to submit, but every number it sees
(skill fit, free hours, overload) is computed here, never invented by the model.
Members are addressed by short handles (M1, M2...) because models copy UUIDs poorly.
"""
from dataclasses import dataclass
from typing import Any

from app.schemas.sprint_plan import MemberLoad, PlanMember, PlannedAssignment, PlanTask, SprintPlanRequest

PRIORITY_RANK = {"urgent": 0, "highest": 0, "high": 1, "medium": 2, "low": 3, "lowest": 4}
EPS = 1e-6


class ToolInputError(ValueError):
    """Bad tool arguments; the message is returned to the model so it can correct itself."""


@dataclass(frozen=True)
class Load:
    overloaded_days: int
    excess_hours: float
    free_hours: float


def _round(value: float) -> float:
    return round(value + 0.0, 1)


class SprintWorkspace:
    def __init__(self, request: SprintPlanRequest):
        self.request = request
        self.tasks: dict[str, PlanTask] = {t.code.upper(): t for t in request.tasks}
        self.members: list[PlanMember] = request.members
        self.handles: dict[str, PlanMember] = {f"M{i + 1}": m for i, m in enumerate(request.members)}
        self.handle_of: dict[str, str] = {m.id: h for h, m in self.handles.items()}

    # ---------- lookups ----------
    def task(self, code: Any) -> PlanTask:
        task = self.tasks.get(str(code or "").strip().upper())
        if task is None:
            raise ToolInputError(f"Unknown task code {code!r}. Use codes from get_backlog.")
        return task

    def member(self, ref: Any) -> PlanMember:
        key = str(ref or "").strip()
        member = self.handles.get(key.upper()) or next((m for m in self.members if m.id == key), None)
        if member is None:
            raise ToolInputError(f"Unknown member {ref!r}. Use handles like M1 from get_backlog.")
        return member

    # ---------- math ----------
    @staticmethod
    def skill_fit(task: PlanTask, member: PlanMember) -> tuple[float | None, list[str], list[str]]:
        if not task.requiredSkills:
            return None, [], []
        levels = {s.skillId: s.level for s in member.skills}
        matched, missing, total = [], [], 0.0
        for req in task.requiredSkills:
            have = levels.get(req.skillId, 0)
            total += min(1.0, have / req.level)
            (matched if have >= req.level else missing).append(
                f"{req.name} {have}/{req.level}" if have else f"{req.name} (none, needs {req.level})")
        return round(total / len(task.requiredSkills), 2), matched, missing

    def load(self, member: PlanMember, tasks: list[PlanTask], days: list[str] | None = None) -> Load:
        """Existing daily load plus the given tasks, evaluated on `days` (default: whole window)."""
        capacity = member.weeklyHours / 5
        daily = dict(member.dailyLoad)
        for task in tasks:
            if task.allocation:
                for day in task.allocation.days:
                    daily[day] = daily.get(day, 0.0) + task.allocation.hoursPerDay
        scope = days if days is not None else sorted(daily)
        over, excess, free = 0, 0.0, 0.0
        for day in scope:
            hours = daily.get(day, 0.0)
            if hours > capacity + EPS:
                over += 1
                excess += hours - capacity
            free += max(0.0, capacity - hours)
        return Load(over, _round(excess), _round(free))

    def candidate_score(self, task: PlanTask, member: PlanMember, extra: list[PlanTask] | None = None) -> dict[str, Any]:
        fit, matched, missing = self.skill_fit(task, member)
        days = task.allocation.days if task.allocation else None
        before = self.load(member, extra or [], days)
        after = self.load(member, [*(extra or []), task], days)
        need = task.hours or 0
        availability = 1.0 if not need else min(1.0, before.free_hours / need)
        score = (0.7 * fit + 0.3 * availability) if fit is not None else availability
        if fit == 0:
            score = 0.0
        return {"member": self.handle_of[member.id], "name": member.fullName, "skillFit": fit,
                "matched": matched, "missing": missing, "freeHoursInTaskDays": before.free_hours if days else None,
                "overloadIfAssigned": {"days": after.overloaded_days, "excessHours": after.excess_hours} if days else None,
                "score": round(score, 3)}

    def overdue(self, task: PlanTask) -> bool:
        return bool(task.dueDate and task.dueDate < self.request.startDate)

    # ---------- tools ----------
    def get_backlog(self) -> dict[str, Any]:
        return {
            "window": {"start": self.request.startDate, "end": self.request.endDate},
            "tasks": [{
                "code": t.code, "title": t.title, "priority": t.priority, "hours": t.hours,
                "start": t.startDate, "due": t.dueDate, "scheduleKnown": t.allocation is not None,
                "overdue": self.overdue(t),
                "requiredSkills": [f"{s.name} L{s.level}" for s in t.requiredSkills],
                "currentAssignee": self.handle_of.get(t.currentAssigneeId or ""),
                "description": t.description[:300],
            } for t in self.request.tasks],
            "members": [{
                "member": self.handle_of[m.id], "name": m.fullName, "role": m.role,
                "weeklyHours": m.weeklyHours, "openTasks": m.openTasks,
                "freeHoursInWindow": self.load(m, []).free_hours,
            } for m in self.members],
        }

    def find_candidates(self, taskCodes: Any = None, limit: Any = 5) -> dict[str, Any]:
        """Rank members for one or more tasks (pass several codes to save steps)."""
        codes = taskCodes if isinstance(taskCodes, list) else [taskCodes]
        if not codes or len(codes) > 20:
            raise ToolInputError("Pass 1 to 20 task codes in taskCodes.")
        try:
            size = max(1, min(10, int(limit)))
        except (TypeError, ValueError):
            size = 5
        results = []
        for code in codes:
            task = self.task(code)
            ranked = sorted((self.candidate_score(task, m) for m in self.members), key=lambda c: (-c["score"], c["member"]))
            notes = []
            if not task.requiredSkills:
                notes.append("No confirmed skill requirements: ranked by availability only; judge suitability from the title.")
            if task.allocation is None:
                notes.append("Schedule/effort is missing, so overload cannot be computed for this task.")
            elif self.overdue(task):
                notes.append("Task is overdue: its remaining hours are compressed into the next working day, so almost any "
                             "assignee shows overload. Prefer the best skill fit and recommend rescheduling in the summary.")
            results.append({"task": task.code, "candidates": ranked[:size], **({"note": " ".join(notes)} if notes else {})})
        return {"results": results}

    def get_member(self, member: Any = None) -> dict[str, Any]:
        m = self.member(member)
        capacity = m.weeklyHours / 5
        busiest = sorted(m.dailyLoad.items(), key=lambda kv: -kv[1])[:3]
        return {"member": self.handle_of[m.id], "name": m.fullName, "role": m.role, "weeklyHours": m.weeklyHours,
                "dailyCapacity": _round(capacity), "openTasks": m.openTasks,
                "skills": [f"{s.name} L{s.level}" for s in sorted(m.skills, key=lambda s: -s.level)[:15]],
                "freeHoursInWindow": self.load(m, []).free_hours,
                "busiestDays": [{"date": d, "hours": _round(h)} for d, h in busiest if h > 0]}

    def _parse_plan(self, assignments: Any, require_reason: bool) -> list[tuple[PlanTask, PlanMember | None, str]]:
        if not isinstance(assignments, list) or not assignments:
            raise ToolInputError("assignments must be a non-empty list.")
        parsed, seen = [], set()
        for item in assignments:
            if not isinstance(item, dict):
                raise ToolInputError("Each assignment must be an object with taskCode and member.")
            task = self.task(item.get("taskCode"))
            if task.code in seen:
                raise ToolInputError(f"Task {task.code} appears more than once.")
            seen.add(task.code)
            ref = item.get("member")
            member = None if ref in (None, "", "none", "None", "unassigned") else self.member(ref)
            reason = str(item.get("reason") or "").strip()
            if require_reason and not reason:
                raise ToolInputError(f"Give a short reason for {task.code}.")
            parsed.append((task, member, reason[:400]))
        return parsed

    def evaluate(self, plan: list[tuple[PlanTask, PlanMember | None, str]]) -> tuple[list[MemberLoad], list[str], set[str]]:
        """Returns loads, human-readable issues and the members this plan pushes (further) over capacity."""
        by_member: dict[str, list[PlanTask]] = {}
        issues: list[str] = []
        pushed: set[str] = set()
        for task, member, _ in plan:
            if member is None:
                continue
            by_member.setdefault(member.id, []).append(task)
            fit, _, missing = self.skill_fit(task, member)
            if fit is not None and fit < 0.5:
                issues.append(f"{task.code} -> {self.handle_of[member.id]}: weak skill fit {fit} (missing {', '.join(missing)}).")
        loads = []
        for member in self.members:
            planned = by_member.get(member.id, [])
            if not planned:
                continue
            load = self.load(member, planned)
            loads.append(MemberLoad(userId=member.id, fullName=member.fullName, overloadedDays=load.overloaded_days,
                                    excessHours=load.excess_hours, plannedTasks=len(planned)))
            baseline = self.load(member, [])
            if load.excess_hours > baseline.excess_hours + EPS:
                pushed.add(member.id)
                added = load.overloaded_days - baseline.overloaded_days
                issues.append(f"{self.handle_of[member.id]} ({member.fullName}) is over capacity on {load.overloaded_days} days "
                              f"(+{_round(load.excess_hours - baseline.excess_hours)}h caused by this plan, "
                              f"{max(0, added)} new overloaded days).")
        return loads, issues, pushed

    def check_plan(self, assignments: Any = None) -> dict[str, Any]:
        plan = self._parse_plan(assignments, require_reason=False)
        loads, issues, _ = self.evaluate(plan)
        missing = [t.code for t in self.request.tasks if t.code not in {p[0].code for p in plan}]
        return {"ok": not issues, "issues": issues,
                "members": [{"member": self.handle_of[l.userId], "name": l.fullName, "plannedTasks": l.plannedTasks,
                             "overloadedDays": l.overloadedDays, "excessHours": l.excessHours} for l in loads],
                **({"tasksNotInPlan": missing} if missing else {})}

    def finalize(self, assignments: Any) -> tuple[list[PlannedAssignment], list[MemberLoad]]:
        plan = self._parse_plan(assignments, require_reason=True)
        missing = [t.code for t in self.request.tasks if t.code not in {p[0].code for p in plan}]
        if missing:
            raise ToolInputError(f"Plan must cover every task; add {', '.join(missing)} (member null to leave unassigned).")
        unskilled = [f"{t.code}->{self.handle_of[m.id]}" for t, m, _ in plan if m and self.skill_fit(t, m)[0] == 0]
        if unskilled:
            raise ToolInputError(f"These members have none of the required skills: {', '.join(unskilled)}. "
                                 "Pick a candidate with skill fit > 0 from find_candidates, or set member null.")
        return self._result(plan)

    def _result(self, plan: list[tuple[PlanTask, PlanMember | None, str]]) -> tuple[list[PlannedAssignment], list[MemberLoad]]:
        loads, _, overloaded = self.evaluate(plan)
        result = []
        for task, member, reason in plan:
            fit = self.skill_fit(task, member)[0] if member else None
            warnings = []
            if member and member.id in overloaded:
                warnings.append("overload")
            if fit is not None and fit < 0.5:
                warnings.append("weak_skill_fit")
            if task.allocation is None:
                warnings.append("schedule_unknown")
            elif self.overdue(task):
                warnings.append("overdue")
            result.append(PlannedAssignment(taskId=task.id, userId=member.id if member else None,
                                            reason=reason, skillFit=fit, warnings=warnings))
        return result, loads

    def greedy_plan(self) -> tuple[list[PlannedAssignment], list[MemberLoad]]:
        """Deterministic fallback used when the model does not submit a valid plan in time."""
        order = sorted(self.request.tasks, key=lambda t: (PRIORITY_RANK.get((t.priority or "").lower(), 5), t.dueDate or "9999", t.code))
        taken: dict[str, list[PlanTask]] = {}
        plan = []
        for task in order:
            scored = [(self.candidate_score(task, m, taken.get(m.id)), m) for m in self.members]
            usable = [(c, m) for c, m in scored if c["score"] > 0]
            no_overload = [(c, m) for c, m in usable if not (c["overloadIfAssigned"] or {}).get("days")]
            pick = max(no_overload or usable, key=lambda cm: (cm[0]["score"], cm[0]["member"]), default=None)
            if pick is None:
                plan.append((task, None, "No member has the required skills; left unassigned."))
                continue
            c, member = pick
            taken.setdefault(member.id, []).append(task)
            fit = "unknown skill fit" if c["skillFit"] is None else f"skill fit {c['skillFit']}"
            plan.append((task, member, f"Best available by score ({fit}); fallback rule, not agent reasoning."))
        by_code = {t.code: i for i, t in enumerate(self.request.tasks)}
        plan.sort(key=lambda p: by_code[p[0].code])
        return self._result(plan)
