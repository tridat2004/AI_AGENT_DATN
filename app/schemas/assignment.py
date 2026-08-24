from typing import Any

from pydantic import BaseModel, Field


class SkillInput(BaseModel):
    skillName: str
    levelScore: int = Field(ge=1, le=100)


class CandidateInput(BaseModel):
    userId: str
    fullName: str
    email: str
    role: str
    skills: list[SkillInput] = Field(default_factory=list)
    openTasksCount: int = 0
    isCurrentAssignee: bool = False


class TaskInput(BaseModel):
    id: str
    title: str
    description: str | None = None
    taskType: str
    priority: str


class RecommendRequest(BaseModel):
    task: TaskInput
    candidates: list[CandidateInput]


class RecommendResponse(BaseModel):
    recommendedUserId: str
    finalScore: float
    reasonText: str
    scoreBreakdownJson: dict[str, float] | None = None
    topCandidates: list[dict[str, Any]] = Field(default_factory=list)
