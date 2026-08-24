from typing import Literal

from pydantic import BaseModel


class StatusSummary(BaseModel):
    code: str
    name: str
    count: int


class PrioritySummary(BaseModel):
    code: str
    name: str
    count: int


class WorkloadSummary(BaseModel):
    fullName: str
    role: str
    totalAssignedTasks: int
    openTasks: int
    doneTasks: int


class DueSummary(BaseModel):
    overdueTasks: int
    dueToday: int
    dueThisWeek: int


class LatestRecommendation(BaseModel):
    taskCode: str
    recommendedUserFullName: str
    finalScore: float
    reasonText: str | None = None
    createdAt: str


class AiUsageSummary(BaseModel):
    totalRecommendations: int
    latestRecommendation: LatestRecommendation | None = None


class RecentActivity(BaseModel):
    fieldName: str
    oldValue: str | None = None
    newValue: str | None = None
    taskCode: str
    taskTitle: str
    changedByFullName: str
    createdAt: str


class ProjectInfo(BaseModel):
    id: str
    name: str
    projectKey: str
    description: str | None = None


class TaskSummary(BaseModel):
    totalTasks: int
    byStatus: list[StatusSummary]


class ProjectSummaryRequest(BaseModel):
    project: ProjectInfo
    taskSummary: TaskSummary
    prioritySummary: list[PrioritySummary]
    workloadSummary: list[WorkloadSummary]
    dueSummary: DueSummary
    aiUsageSummary: AiUsageSummary
    recentActivities: list[RecentActivity]


class ProjectSummaryResponse(BaseModel):
    overallSummary: str
    projectHealth: Literal["good", "medium", "at_risk"]
    topRisks: list[str]
    teamWorkloadSummary: str
    recommendedActions: list[str]
    shortPMSummary: str
