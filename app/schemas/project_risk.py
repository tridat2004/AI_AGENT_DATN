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


class RecentActivity(BaseModel):
    fieldName: str
    oldValue: str | None = None
    newValue: str | None = None
    taskCode: str
    taskTitle: str
    changedByFullName: str
    createdAt: str


class ProjectTask(BaseModel):
    id: str
    taskCode: str
    title: str
    description: str | None = None
    statusCode: str
    statusName: str
    priorityCode: str
    priorityName: str
    assigneeFullName: str | None = None
    dueDate: str | None = None
    estimatedHours: int | None = None
    updatedAt: str


class ProjectInfo(BaseModel):
    id: str
    name: str
    projectKey: str
    description: str | None = None


class TaskSummary(BaseModel):
    totalTasks: int
    byStatus: list[StatusSummary]


class ProjectRiskSummaryRequest(BaseModel):
    project: ProjectInfo
    taskSummary: TaskSummary
    prioritySummary: list[PrioritySummary]
    workloadSummary: list[WorkloadSummary]
    dueSummary: DueSummary
    recentActivities: list[RecentActivity]
    tasks: list[ProjectTask]


class OverloadedMember(BaseModel):
    fullName: str
    openTasks: int


class TaskNeedingAttention(BaseModel):
    taskCode: str
    title: str
    reason: str


class ProjectRiskSummaryResponse(BaseModel):
    projectRiskLevel: Literal["good", "medium", "at_risk"]
    topRisks: list[str]
    overloadedMembers: list[OverloadedMember]
    tasksNeedingAttention: list[TaskNeedingAttention]
    recommendedActions: list[str]


class TaskRiskProject(BaseModel):
    id: str
    name: str
    projectKey: str


class TaskRiskTask(BaseModel):
    id: str
    taskCode: str
    title: str
    description: str | None = None
    statusCode: str
    statusName: str
    priorityCode: str
    priorityName: str
    assigneeFullName: str | None = None
    dueDate: str | None = None
    estimatedHours: int | None = None
    createdAt: str
    updatedAt: str


class TaskRiskActivity(BaseModel):
    fieldName: str
    oldValue: str | None = None
    newValue: str | None = None
    changedByFullName: str
    createdAt: str


class TaskRiskComment(BaseModel):
    authorFullName: str
    content: str
    createdAt: str


class WorkloadContext(BaseModel):
    assigneeOpenTasks: int | None = None
    assigneeDoneTasks: int | None = None


class TaskRiskRequest(BaseModel):
    project: TaskRiskProject
    task: TaskRiskTask
    recentActivities: list[TaskRiskActivity]
    comments: list[TaskRiskComment]
    workloadContext: WorkloadContext


class TaskRiskResponse(BaseModel):
    taskRiskLevel: Literal["good", "medium", "at_risk"]
    reasons: list[str]
    blockerSummary: str
    shouldEscalatePriority: bool
    suggestedPriorityCode: Literal["low", "medium", "high"] | None = None
    suggestedNextAction: str
