"""Fixed synthetic scenarios for comparing assignment methods.

Everything comes from a seed, so each run of the evaluation sees exactly the same teams and tasks.
The people and skills are made up; they mirror the style of the demo dataset.
"""
import random
from datetime import date, timedelta

from app.schemas.sprint_plan import SprintPlanRequest

SEED = 2026
START = date(2027, 1, 4)  # a Monday; the window is two working weeks
DAYS = [(START + timedelta(days=i)).isoformat() for i in range(12) if (START + timedelta(days=i)).weekday() < 5]
TEAM_SIZE = 7
SCENARIOS_PER_LEVEL = 4
# Share of each person's daily capacity already taken by other projects (average).
WORKLOAD = {"nhẹ": 0.2, "vừa": 0.5, "căng": 0.8}
TASK_COUNT = {"nhẹ": 8, "vừa": 10, "căng": 12}

PEOPLE = [  # name, skills, typical level, hours per week
    ("Minh An", ["NestJS", "Authentication", "API design", "PostgreSQL"], 5, 40),
    ("Quoc Binh", ["NestJS", "Authentication", "API design", "PostgreSQL"], 4, 40),
    ("Mai Chi", ["React", "TypeScript", "CSS", "UI design"], 4, 40),
    ("Anh Dung", ["React", "TypeScript", "JavaScript", "Testing"], 3, 32),
    ("Thu Ha", ["Testing", "SQL", "Authentication"], 4, 40),
    ("Gia Huy", ["Docker", "Python", "PostgreSQL", "SQL"], 4, 40),
    ("Ngoc Lan", ["Python", "SQL", "Database design", "PostgreSQL"], 5, 40),
    ("Quang Minh", ["Python", "FastAPI", "SQL", "API design"], 3, 24),
    ("Bao Ngoc", ["Figma", "UI design", "CSS"], 4, 32),
    ("Duc Phuc", ["Testing", "JavaScript", "SQL"], 3, 40),
    ("Huyen Trang", ["React", "TypeScript", "UI design"], 2, 24),
    ("Tuan Khoa", ["Java", "SQL", "Database design", "Authentication"], 4, 40),
]
WORK = [  # title, required skills
    ("Implement sign-in", ["Authentication", "NestJS"]),
    ("Build product list page", ["React", "TypeScript"]),
    ("Design checkout screens", ["Figma", "UI design"]),
    ("Create order API", ["NestJS", "API design"]),
    ("Write regression tests", ["Testing"]),
    ("Set up container deployment", ["Docker"]),
    ("Build daily import job", ["Python", "SQL"]),
    ("Model reporting tables", ["Database design", "PostgreSQL"]),
    ("Create reporting endpoint", ["FastAPI", "API design"]),
    ("Fix form validation", ["JavaScript", "Testing"]),
    ("Restyle dashboard", ["CSS", "UI design"]),
    ("Optimize slow queries", ["SQL", "PostgreSQL"]),
    ("Build customer lookup service", ["Java", "SQL"]),
    ("Add search page", ["React"]),
]


def _skill(name: str, level: int) -> dict:
    return {"skillId": name.lower().replace(" ", "-"), "name": name, "level": max(1, min(5, level))}


def _scenario(rng: random.Random, number: int, workload: str) -> SprintPlanRequest:
    members = []
    for index, (name, skills, level, weekly) in enumerate(sorted(rng.sample(PEOPLE, TEAM_SIZE))):
        usage = [max(0.0, min(1.2, rng.gauss(WORKLOAD[workload], 0.25))) for _ in range(2)]  # one value per week
        load = {day: round(weekly / 5 * usage[i // 5], 1) for i, day in enumerate(DAYS)}
        members.append({
            "id": f"s{number}-m{index + 1}", "fullName": name, "role": "Member", "weeklyHours": weekly,
            "openTasks": sum(value > 0 for value in usage), "dailyLoad": load,
            "skills": [_skill(s, level + rng.choice([-1, 0, 0, 1])) for s in skills],
        })
    tasks = []
    for index, (title, skills) in enumerate(rng.sample(WORK, TASK_COUNT[workload])):
        length = rng.randint(2, 5)
        first = rng.randint(0, len(DAYS) - length)
        days, hours = DAYS[first:first + length], rng.choice([4, 6, 8, 12, 16, 20])
        tasks.append({
            "id": f"s{number}-t{index + 1}", "code": f"S{number:02d}-{index + 1}", "title": title,
            "priority": rng.choice(["low", "medium", "high", "urgent"]), "hours": hours,
            "startDate": days[0], "dueDate": days[-1],
            "allocation": {"days": days, "hoursPerDay": round(hours / length, 2)},
            "requiredSkills": [_skill(s, rng.randint(2, 4)) for s in skills],
        })
    return SprintPlanRequest.model_validate({
        "projectName": f"Scenario {number}", "startDate": DAYS[0], "endDate": DAYS[-1], "tasks": tasks, "members": members,
    })


def build_scenarios() -> list[tuple[str, str, SprintPlanRequest]]:
    """(scenario id, workload level, request) for every scenario, always in the same order."""
    rng = random.Random(SEED)
    result = []
    for workload in WORKLOAD:
        for _ in range(SCENARIOS_PER_LEVEL):
            number = len(result) + 1
            result.append((f"S{number:02d}", workload, _scenario(rng, number, workload)))
    return result
