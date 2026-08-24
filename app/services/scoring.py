from typing import Any

from app.schemas.assignment import (
    CandidateInput,
    RecommendRequest,
    RecommendResponse,
    TaskInput,
)


def extract_keywords(task: TaskInput) -> list[str]:
    raw = (
        f"{task.title} "
        f"{task.description or ''} "
        f"{task.taskType} "
        f"{task.priority}"
    )

    words = [
        word.strip().lower()
        for word in raw.replace(",", "").replace(".", "").split()
    ]

    return [word for word in words if len(word) >= 3]


def compute_skill_match(
    task: TaskInput,
    candidate: CandidateInput,
) -> float:
    keywords = extract_keywords(task)

    if not candidate.skills:
        return 0.1

    matched_scores: list[float] = []

    for skill in candidate.skills:
        skill_name = skill.skillName.lower()

        if any(
            keyword in skill_name or skill_name in keyword
            for keyword in keywords
        ):
            matched_scores.append(skill.levelScore / 100)

    if matched_scores:
        return sum(matched_scores) / len(matched_scores)

    average_score = sum(
        skill.levelScore for skill in candidate.skills
    ) / len(candidate.skills)

    return average_score / 100 * 0.5


def compute_workload_score(open_tasks_count: int) -> float:
    if open_tasks_count <= 0:
        return 1.0

    if open_tasks_count >= 10:
        return 0.0

    return 1 - open_tasks_count / 10


def compute_continuity_score(
    is_current_assignee: bool,
) -> float:
    return 1.0 if is_current_assignee else 0.0


def build_recommendation(
    payload: RecommendRequest,
) -> RecommendResponse:
    if not payload.candidates:
        raise ValueError("No candidates provided")

    ranked: list[dict[str, Any]] = []

    for candidate in payload.candidates:
        skill_match = compute_skill_match(
            payload.task,
            candidate,
        )
        workload_score = compute_workload_score(
            candidate.openTasksCount,
        )
        continuity_score = compute_continuity_score(
            candidate.isCurrentAssignee,
        )

        final_score = (
            skill_match * 0.65
            + workload_score * 0.30
            + continuity_score * 0.05
        )

        ranked.append({
            "userId": candidate.userId,
            "fullName": candidate.fullName,
            "finalScore": round(final_score, 4),
            "scoreBreakdownJson": {
                "skillMatch": round(skill_match, 4),
                "workloadScore": round(workload_score, 4),
                "continuityScore": round(continuity_score, 4),
            },
            "reasonText": (
                f"{candidate.fullName} có mức độ phù hợp kỹ năng "
                f"và workload tốt. "
                f"Số task đang mở: {candidate.openTasksCount}."
            ),
        })

    ranked.sort(
        key=lambda candidate: candidate["finalScore"],
        reverse=True,
    )

    best = ranked[0]

    return RecommendResponse(
        recommendedUserId=best["userId"],
        finalScore=best["finalScore"],
        reasonText=best["reasonText"],
        scoreBreakdownJson=best["scoreBreakdownJson"],
        topCandidates=ranked[:3],
    )