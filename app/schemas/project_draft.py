from datetime import date
from pydantic import BaseModel, ConfigDict, Field, model_validator

class ProjectDraftRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    name: str = Field(min_length=1, max_length=150)
    idea: str = Field(min_length=1, max_length=8000)
    startDate: date | None = None
    endDate: date | None = None

    @model_validator(mode='after')
    def dates_in_order(self):
        if self.startDate and self.endDate and self.endDate < self.startDate:
            raise ValueError('End date must not be before start date')
        return self

class DraftTask(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    title: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)

class ProjectDraftResponse(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    objective: str = Field(min_length=1, max_length=2000)
    scope: str = Field(min_length=1, max_length=4000)
    tasks: list[DraftTask] = Field(min_length=1, max_length=20)
