from pydantic import BaseModel, Field
from typing import List

class SkillGap(BaseModel):
    skill_name: str = Field(description="The name of the missing skill or technology")
    category: str = Field(description="Categorize as: Core Concept, Tool/Framework, Soft Skill, or Industry Knowledge")
    criticality: str = Field(description="Rank as: High (dealbreaker), Medium (important), Low (bonus)")
    reasoning: str = Field(description="Brief explanation of why this skill is needed for the target role")

class SkillGapResponse(BaseModel):
    status: str = "success"
    analyzed_gaps: List[SkillGap] = Field(description="Detailed breakdown of identified skill gaps")
    primary_focus_area: str = Field(description="The single most important thematic area the candidate needs to study")
    estimated_learning_hours: int = Field(description="Rough estimate of hours needed to bridge the High criticality gaps")