from typing import Annotated
from pydantic import BaseModel, Field, model_validator

Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]

class SkillInput(BaseModel):
    skillName: str = Field(min_length=1)
    levelScore: int = Field(ge=1, le=100)

class CompletedTaskInput(BaseModel):
    title: str
    description: str | None = None
    taskType: str

class CandidateInput(BaseModel):
    userId: str
    fullName: str
    email: str
    role: str
    skills: list[SkillInput] = Field(default_factory=list)
    openTasksCount: int = Field(default=0, ge=0)
    isCurrentAssignee: bool = False
    completedTasks: list[CompletedTaskInput] = Field(default_factory=list, max_length=20)

class TaskInput(CompletedTaskInput):
    id: str
    priority: str

class RecommendRequest(BaseModel):
    task: TaskInput
    candidates: list[CandidateInput] = Field(min_length=1)

    @model_validator(mode='after')
    def unique_candidates(self):
        if len({c.userId for c in self.candidates}) != len(self.candidates):
            raise ValueError('Candidate IDs must be unique')
        return self

class RankedCandidate(BaseModel):
    userId: str
    fullName: str
    finalScore: Score
    reasonText: str
    scoreBreakdownJson: dict[str, Score]
    missingEvidence: list[str]

class RecommendResponse(BaseModel):
    recommendedUserId: str
    finalScore: Score
    reasonText: str
    scoreBreakdownJson: dict[str, Score]
    algorithmVersion: str = 'rules-v2'
    topCandidates: list[RankedCandidate] = Field(min_length=1, max_length=3)
