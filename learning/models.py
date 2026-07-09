from pydantic import BaseModel, Field
from typing import List

class DailyTask(BaseModel):
    day: str = Field(description="Period label matching the requested granularity, e.g. 'Day 1', 'Week 3', 'Month 2'")
    topic: str = Field(description="The specific concept to study")
    action_item: str = Field(description="What exactly the user needs to do (e.g., 'Read documentation', 'Build a script')")
    estimated_hours: int = Field(description="Hours required for this task")

class LearningRoadmap(BaseModel):
    status: str = "success"
    focus_area: str = Field(description="The overarching theme of this roadmap")
    daily_schedule: List[DailyTask] = Field(description="Period-by-period breakdown of study tasks, matching the requested duration and granularity")
    capstone_project: str = Field(description="A small mini-project to build at the end to solidify these skills")