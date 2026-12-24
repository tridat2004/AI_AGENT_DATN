"""Compares assignment methods on the fixed scenarios.

python -m evaluation.run agent    # runs the agent (calls the configured model); resumes if interrupted
python -m evaluation.run manual   # writes blank sheets for people to fill in
python -m evaluation.run report   # scores everything and writes results/report.md (no model calls)
"""
import argparse
import asyncio
import json
import time
from pathlib import Path
from statistics import mean

from evaluation.manual import read_sheet, write_sheet
from evaluation.methods import greedy, skill_only
from evaluation.metrics import score
from evaluation.scenarios import SEED, WORKLOAD, build_scenarios

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "agent-runs.jsonl"
MANUAL = Path(__file__).parent / "manual"
MANUAL_SCENARIOS = ("S01", "S05", "S09")  # the first of each workload level
REPEATS = 3
PARALLEL = 3
CALL_INTERVAL = 4.6  # seconds between model calls: the Gemini free tier allows 15 per minute


class PacedModel:
    """Spaces out model calls across all runs, and counts only the time spent on the calls themselves."""
    _lock = asyncio.Lock()
    _next = 0.0

    def __init__(self, model):
        self.model, self.seconds = model, 0.0

    @property
    def name(self) -> str:
        return self.model.name

    async def next_turn(self, **kwargs):
        async with PacedModel._lock:
            await asyncio.sleep(max(0.0, PacedModel._next - time.monotonic()))
            PacedModel._next = time.monotonic() + CALL_INTERVAL
        started = time.monotonic()
        try:
            return await self.model.next_turn(**kwargs)
        finally:
            self.seconds += time.monotonic() - started


def load_runs() -> list[dict]:
    return [json.loads(line) for line in RUNS.read_text(encoding="utf-8").splitlines()] if RUNS.exists() else []


async def run_agent() -> None:
    from app.core.ai_provider import get_chat_model
    from app.core.config import settings
    from app.services.sprint_agent.agent import run_sprint_agent

    settings.gemini_fallback_models = ""  # measure one model, not a mix
    RESULTS.mkdir(exist_ok=True)
    done = {(r["scenario"], r["repeat"]) for r in load_runs() if "error" not in r}
    gate = asyncio.Semaphore(PARALLEL)

    async def one(scenario_id: str, request, repeat: int) -> None:
        async with gate:
            model = PacedModel(get_chat_model("evaluation"))
            entry = {"scenario": scenario_id, "repeat": repeat}
            try:
                result = await run_sprint_agent(request, model)
                entry |= {"plan": {a.taskId: a.userId for a in result.assignments}, "completed": result.completedByAgent,
                          "steps": result.steps, "model": result.model}
            except Exception as error:  # a failed run is a result too: keep it and go on
                entry["error"] = f"{type(error).__name__}: {error}"[:300]
            entry["seconds"] = round(model.seconds, 1)
        with RUNS.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        print(scenario_id, repeat, entry.get("error") or f"{entry['steps']} steps, completed={entry['completed']}", f"{entry['seconds']}s", flush=True)

    await asyncio.gather(*(one(sid, request, repeat) for repeat in range(1, REPEATS + 1)
                           for sid, _, request in build_scenarios() if (sid, repeat) not in done))


def average(rows: list[dict]) -> dict[str, float]:
    return {key: mean(r[key] for r in rows) for key in rows[0]}


def _row(name: str, rows: list[dict]) -> str:
    a = average(rows)
    return (f"| {name} | {a['skillFit'] * 100:.1f}% | {a['overloadHours']:.1f} | {a['overloadDays']:.1f} | "
            f"{sum(r['assigned'] for r in rows) / sum(r['tasks'] for r in rows) * 100:.1f}% | {a['weakFits']:.1f} |")


HEADER = ["| Cách phân công | Độ khớp kỹ năng | Giờ quá tải thêm | Ngày quá tải thêm | Task có người làm | Task khớp dưới 50% |",
          "|---|---|---|---|---|---|"]


def build_report() -> str:
    scenarios = build_scenarios()
    by_id = {sid: request for sid, _, request in scenarios}
    runs = load_runs()
    # A retried run replaces its earlier failure.
    latest = {(r["scenario"], r["repeat"]): r for r in runs}
    good = [r for r in latest.values() if "plan" in r]
    failed = sum("error" in r for r in runs)  # retried failures still count
    simple = {name: {sid: score(request, method(request)) for sid, _, request in scenarios}
              for name, method in (("Chỉ xét kỹ năng", skill_only), ("Thuật toán", greedy))}
    # Repeats are averaged first, so every scenario has the same weight.
    agent = {}
    for sid in by_id:
        scored = [score(by_id[sid], r["plan"]) for r in good if r["scenario"] == sid]
        if scored:
            agent[sid] = average(scored)
    # Compare on the same scenarios only: partial agent results must not be set against all scenarios.
    if agent:
        scenarios = [s for s in scenarios if s[0] in agent]
    compared = {**simple, "Agent": agent}

    lines = ["# Kết quả so sánh các cách phân công", "",
             f"{len(scenarios)}/{len(by_id)} kịch bản giả lập (seed {SEED}), {sum(len(r.tasks) for _, _, r in scenarios)} task. "
             "Mỗi số là trung bình trên một kịch bản. \"Giờ quá tải thêm\" chỉ tính phần do kế hoạch gây ra.", ""]
    for level in (None, *WORKLOAD):
        ids = [sid for sid, workload, _ in scenarios if level in (None, workload)]
        if not ids:
            continue
        lines += [f"## {'Tất cả kịch bản' if level is None else f'Tải công việc {level}'}", "", *HEADER]
        lines += [_row(name, [rows[sid] for sid in ids]) for name, rows in compared.items() if rows]
        lines.append("")
    if good:
        lines += ["## Agent so với thuật toán, theo từng kịch bản", "",
                  "| Kịch bản | Tải | Khớp kỹ năng: thuật toán → agent | Giờ quá tải thêm: thuật toán → agent |", "|---|---|---|---|"]
        for sid, workload, _ in scenarios:
            if sid in agent:
                g, a = simple["Thuật toán"][sid], agent[sid]
                lines.append(f"| {sid} | {workload} | {g['skillFit'] * 100:.0f}% → {a['skillFit'] * 100:.0f}% | {g['overloadHours']:.1f} → {a['overloadHours']:.1f} |")
        seconds = sorted(r["seconds"] for r in good)
        repeated = {sid: [json.dumps(r["plan"], sort_keys=True) for r in good if r["scenario"] == sid] for sid in agent}
        repeated = {sid: plans for sid, plans in repeated.items() if len(plans) == REPEATS}
        lines += ["", "## Độ ổn định của agent", "",
                  f"- Số lần chạy: {len(runs)}, trong đó {failed} lần lỗi khi gọi mô hình (được chạy lại)",
                  f"- Tự hoàn thành, không cần thuật toán dự phòng: {sum(r['completed'] for r in good)}/{len(good)}",
                  f"- Số bước trung bình: {mean(r['steps'] for r in good):.1f}",
                  f"- Thời gian mô hình xử lý (không tính thời gian chờ do giới hạn số lần gọi): trung vị {seconds[len(seconds) // 2]:.1f}s, lâu nhất {seconds[-1]:.1f}s",
                  f"- Kịch bản cho cùng một kế hoạch ở cả {REPEATS} lần chạy: {sum(len(set(p)) == 1 for p in repeated.values())}/{len(repeated)}",
                  f"- Mô hình: {', '.join(sorted({r['model'] for r in good}))}", ""]
    manual = {sid: plan for sid in MANUAL_SCENARIOS
              if (path := MANUAL / f"{sid}.csv").exists() and (plan := read_sheet(path, by_id[sid]))}
    lines += ["## Phân công thủ công", ""]
    if manual:
        lines += [f"Chỉ so trên các kịch bản đã làm thủ công: {', '.join(manual)}.", "", *HEADER,
                  _row("Thủ công", [score(by_id[sid], plan) for sid, plan in manual.items()])]
        lines += [_row(name, [rows[sid] for sid in manual]) for name, rows in compared.items() if all(s in rows for s in manual)]
    else:
        lines.append("Chưa có dữ liệu. Điền các file trong `evaluation/manual/` rồi chạy lại báo cáo.")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["agent", "manual", "report"])
    action = parser.parse_args().action
    if action == "agent":
        asyncio.run(run_agent())
    elif action == "manual":
        for sid, _, request in build_scenarios():
            if sid in MANUAL_SCENARIOS and not (MANUAL / f"{sid}.csv").exists():  # never overwrite a filled sheet
                write_sheet(MANUAL, sid, request)
        print(f"Sheets are in {MANUAL}")
    else:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / "report.md").write_text(build_report(), encoding="utf-8")
        print(f"Wrote {RESULTS / 'report.md'}")


if __name__ == "__main__":
    main()
