"""Sprint assignment agent contract. The core API sends a read-only snapshot; the agent only proposes."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DateStr = str  # YYYY-MM-DD, validated by the core API that computes allocations


class SkillLevel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skillId: str
    name: str = Field(min_length=1, max_length=120)
    level: int = Field(ge=1, le=5)


class Allocation(BaseModel):
    """How the task's remaining effort spreads over working days (same math as the core API)."""
    model_config = ConfigDict(extra="forbid")
    days: list[DateStr] = Field(max_length=120)
    # Overdue work is compressed onto the next working day, so this can exceed 24 (that is real overload).
    hoursPerDay: float = Field(ge=0, le=10000)


class PlanTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str
    code: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)
    priority: str | None = None
    hours: float | None = Field(default=None, ge=0)
    startDate: DateStr | None = None
    dueDate: DateStr | None = None
    allocation: Allocation | None = None
    requiredSkills: list[SkillLevel] = Field(default_factory=list, max_length=20)
    currentAssigneeId: str | None = None


class PlanMember(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str
    fullName: str = Field(min_length=1, max_length=255)
    role: str = Field(default="", max_length=60)
    weeklyHours: float = Field(ge=0, le=168)
    openTasks: int = Field(default=0, ge=0)
    skills: list[SkillLevel] = Field(default_factory=list, max_length=100)
    dailyLoad: dict[DateStr, float] = Field(default_factory=dict, max_length=400)


class SprintPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projectName: str = Field(min_length=1, max_length=255)
    startDate: DateStr
    endDate: DateStr
    tasks: list[PlanTask] = Field(min_length=1, max_length=20)
    members: list[PlanMember] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({t.id for t in self.tasks}) != len(self.tasks) or len({t.code for t in self.tasks}) != len(self.tasks):
            raise ValueError("Duplicate task ids or codes")
        if len({m.id for m in self.members}) != len(self.members):
            raise ValueError("Duplicate member ids")
        return self


class PlannedAssignment(BaseModel):
    taskId: str
    userId: str | None
    reason: str
    skillFit: float | None = None
    warnings: list[str] = Field(default_factory=list)


class MemberLoad(BaseModel):
    userId: str
    fullName: str
    overloadedDays: int
    excessHours: float
    plannedTasks: int


class TraceStep(BaseModel):
    step: int
    kind: Literal["tool", "note", "error", "final"]
    tool: str | None = None
    input: dict = Field(default_factory=dict)
    output: str = ""
    thought: str = ""


class SprintPlanResponse(BaseModel):
    assignments: list[PlannedAssignment]
    summary: str
    memberLoads: list[MemberLoad]
    trace: list[TraceStep]
    completedByAgent: bool
    steps: int
    model: str
