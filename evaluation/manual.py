"""Sheets a real person fills in, so manual assignment can be scored like the other methods."""
import csv
from pathlib import Path

from app.schemas.sprint_plan import SprintPlanRequest
from evaluation.metrics import Plan

COLUMNS = ["task", "person"]


def write_sheet(folder: Path, scenario_id: str, request: SprintPlanRequest) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {scenario_id}: phân công thủ công", "",
        f"Bấm giờ, đọc hai bảng, rồi điền tên người vào cột `person` của `{scenario_id}.csv`. "
        "Để trống nếu không ai phù hợp. Không xem kết quả của các cách khác trước khi làm.", "",
        "## Thành viên", "", "| Người | Kỹ năng (mức 1-5) | Giờ/ngày | Đã bận mỗi ngày (tuần 1 / tuần 2) |", "|---|---|---|---|",
    ]
    for m in request.members:
        load = list(m.dailyLoad.values())
        lines.append(f"| {m.fullName} | {', '.join(f'{s.name} {s.level}' for s in m.skills)} | {m.weeklyHours / 5:g} | {load[0]:g} / {load[5]:g} |")
    lines += ["", "## Task", "", "| Mã | Việc | Kỹ năng cần | Giờ | Từ | Đến |", "|---|---|---|---|---|---|"]
    for t in request.tasks:
        lines.append(f"| {t.code} | {t.title} | {', '.join(f'{s.name} {s.level}' for s in t.requiredSkills)} | {t.hours:g} | {t.startDate} | {t.dueDate} |")
    (folder / f"{scenario_id}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with (folder / f"{scenario_id}.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows([t.code, ""] for t in request.tasks)


def read_sheet(path: Path, request: SprintPlanRequest) -> Plan | None:
    """The filled plan, or None while the sheet is still blank."""
    people = {m.fullName.lower(): m.id for m in request.members}
    with path.open(newline="", encoding="utf-8-sig") as file:
        rows = {row["task"].strip(): (row["person"] or "").strip() for row in csv.DictReader(file)}
    if not any(rows.values()):
        return None
    plan: Plan = {}
    for task in request.tasks:
        name = rows.get(task.code)
        if name is None:
            raise ValueError(f"{path.name}: missing task {task.code}")
        if name and name.lower() not in people:
            raise ValueError(f"{path.name}: unknown person {name!r} for {task.code}")
        plan[task.id] = people[name.lower()] if name else None
    return plan
