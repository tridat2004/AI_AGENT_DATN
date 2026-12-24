"""Compares the AI and the formula at suggesting one person for one task.

python -m evaluation.single run      # calls the configured model (about 6 minutes on the free tier); resumes if interrupted
python -m evaluation.single report   # writes results/single-report.md (no model calls)
"""
import argparse
import asyncio
import json
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median

from app.api.routes.assignee import AssigneeRequest
from evaluation.single_cases import GROUPS, Case, build_cases, rule_score

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "single-runs.jsonl"
REPEATS = 3
CALL_INTERVAL = 4.6  # seconds between calls: the Gemini free tier allows 15 per minute


def load_runs() -> list[dict]:
    return [json.loads(line) for line in RUNS.read_text(encoding="utf-8").splitlines()] if RUNS.exists() else []


async def run() -> None:
    from app.api.routes.assignee import rank_with_model  # skips the cache, or repeats would be copies
    from app.core.config import settings

    settings.gemini_fallback_models = ""  # measure one model, not a mix
    settings.llm_retries = 0  # count every failure instead of hiding it
    RESULTS.mkdir(exist_ok=True)
    done = {(r["case"], r["repeat"]) for r in load_runs() if "error" not in r}
    todo = [(c, n) for n in range(1, REPEATS + 1) for c in build_cases() if (c.id, n) not in done]

    async def one(case: Case, repeat: int, delay: float) -> None:
        await asyncio.sleep(delay)
        entry, started = {"case": case.id, "repeat": repeat, "model": settings.active_model}, time.monotonic()
        try:
            entry["picks"] = [p.model_dump() for p in (await rank_with_model(case.request)).picks]
        except Exception as error:  # a failed call is a result too
            entry["error"] = f"{type(error).__name__}: {error}"[:300]
        entry["seconds"] = round(time.monotonic() - started, 1)
        with RUNS.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        print(case.id, repeat, entry.get("error") or [p["id"] for p in entry["picks"]], f"{entry['seconds']}s", flush=True)

    await asyncio.gather(*(one(c, n, i * CALL_INTERVAL) for i, (c, n) in enumerate(todo)))


def rule_picks(request: AssigneeRequest) -> list[str]:
    """Everyone tied for the best formula score. Production breaks ties by user id, which is chance."""
    scores = {c.id: rule_score(request, c) for c in request.candidates}
    return [i for i, s in scores.items() if s == max(scores.values())]


def is_dominated(request: AssigneeRequest, pick: str) -> bool:
    """Someone else is at least as good on skill fit, overload and overdue tasks, and better on one of them."""
    facts = {c.id: (c.skillFit, -c.overload.hours, -c.overdueTasks) for c in request.candidates}
    return any(f != facts[pick] and all(a >= b for a, b in zip(f, facts[pick])) for f in facts.values())


def _general_row(name: str, choices: list[tuple[Case, list[str]]]) -> str:
    """Each choice is a case with the people picked for it; several people are averaged."""
    def average(value) -> float:
        return mean(mean(value(case.request, i) for i in ids) for case, ids in choices)

    people = {case.id: {c.id: c for c in case.request.candidates} for case, _ in choices}
    fit = mean(mean(people[case.id][i].skillFit for i in ids) for case, ids in choices)
    hours = mean(mean(people[case.id][i].overload.hours for i in ids) for case, ids in choices)
    return f"| {name} | {fit * 100:.1f}% | {hours:.1f} | {average(is_dominated) * 100:.1f}% |"


def build_report() -> str:
    cases, runs = build_cases(), load_runs()
    good = {(r["case"], r["repeat"]): r for r in runs if "picks" in r}
    top = {c.id: [good[c.id, n]["picks"][0]["id"] for n in range(1, REPEATS + 1) if (c.id, n) in good] for c in cases}
    if any(len(t) != REPEATS for t in top.values()):
        raise SystemExit(f"Only {len(good)}/{len(cases) * REPEATS} runs are done. Run `python -m evaluation.single run` again.")
    general, hard = [c for c in cases if not c.expected], [c for c in cases if c.expected]

    lines = ["# Gợi ý một người cho một task: AI so với công thức", "",
             f"{len(cases)} task giả lập, AI chạy {REPEATS} lần mỗi task. Mô hình: {', '.join(sorted({r['model'] for r in good.values()}))}.", "",
             f"## {len(general)} task thông thường", "",
             "| Cách chọn | Độ khớp kỹ năng | Giờ quá tải của người được chọn | Chọn người thua kém rõ ràng |", "|---|---|---|---|",
             _general_row("Công thức", [(c, rule_picks(c.request)) for c in general]),
             _general_row("AI", [(c, top[c.id]) for c in general]), "",
             "\"Thua kém rõ ràng\": có người khác không kém ở cả kỹ năng, quá tải, task quá hạn, và hơn ở ít nhất một mục.", "",
             f"AI chọn giống công thức: {mean(mean(i in rule_picks(c.request) for i in top[c.id]) for c in general) * 100:.0f}% số lượt.", "",
             f"## {len(hard)} ca khó có đáp án định trước", "", "| Nhóm | Số ca | Công thức chọn đúng | AI chọn đúng |", "|---|---|---|---|"]
    for group, note in GROUPS.items():
        rows = [c for c in hard if c.group == group]
        rule = mean((c.expected in rule_picks(c.request)) / len(rule_picks(c.request)) for c in rows)
        ai = [i == c.expected for c in rows for i in top[c.id]]
        lines.append(f"| {note} | {len(rows)} | {rule * 100:.0f}% | {mean(ai) * 100:.0f}% ({sum(ai)}/{len(ai)} lượt) |")
    lines += ["", "Khi nhiều người bằng điểm công thức, tỉ lệ đúng là xác suất chọn trúng ngẫu nhiên.", "",
              "## Độ ổn định và tốc độ của AI", ""]
    seconds = sorted(r["seconds"] for r in good.values())
    orders = {c.id: {tuple(p["id"] for p in good[c.id, n]["picks"]) for n in range(1, REPEATS + 1)} for c in cases}
    lines += [f"- Cùng một người đứng đầu ở cả {REPEATS} lần: {sum(len(set(t)) == 1 for t in top.values())}/{len(cases)} task",
              f"- Cùng thứ tự cả danh sách ở cả {REPEATS} lần: {sum(len(o) == 1 for o in orders.values())}/{len(cases)} task",
              f"- Số lần gọi: {len(runs)}, trong đó {sum('error' in r for r in runs)} lần lỗi (được chạy lại)",
              f"- Thời gian: trung vị {median(seconds):.1f}s, lâu nhất {seconds[-1]:.1f}s", "",
              "## Từng task", "", "| Task | Nhóm | Đáp án | Công thức | AI (3 lần) |", "|---|---|---|---|---|"]
    for c in cases:
        picked = ", ".join(f"{i} ×{n}" for i, n in Counter(top[c.id]).most_common())
        lines.append(f"| {c.id} {c.request.task.title} | {c.group} | {c.expected or '-'} | {' / '.join(rule_picks(c.request))} | {picked} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["run", "report"])
    if parser.parse_args().action == "run":
        asyncio.run(run())
    else:
        (RESULTS / "single-report.md").write_text(build_report(), encoding="utf-8")
        print(f"Wrote {RESULTS / 'single-report.md'}")


if __name__ == "__main__":
    main()
