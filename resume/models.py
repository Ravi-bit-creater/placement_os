from pydantic import BaseModel, Field
from typing import List, Optional


class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(description="Raw text content parsed from the candidate's resume")
    target_jd: Optional[str] = Field(default=None, description="Optional job description text to cross-match against")


class ATSScoreBreakdown(BaseModel):
    overall_score: int = Field(ge=0, le=100, description="Overall ATS compatibility score on a scale of 0 to 100.")
    keyword_match_score: int = Field(ge=0, le=100, description="Score for technical keyword matching on a scale of 0 to 100.")
    formatting_score: int = Field(ge=0, le=100, description="Score for resume formatting on a scale of 0 to 100.")
    impact_metrics_score: int = Field(ge=0, le=100, description="Score for quantifiable impact metrics on a scale of 0 to 100.")


class SectionEdit(BaseModel):
    original: str = Field(description="The exact original text from this section to replace.")
    suggestion: str = Field(description="The optimized rewrite. STRICT RULE: DO NOT use percentages.")
    justification: str = Field(description="Explanation of why this improvement was made.")


class SectionReview(BaseModel):
    section: str = Field(description="Exact section heading as it appears in the resume")
    needs_suggestion: bool
    edits: List[SectionEdit] = Field(
        default_factory=list, 
        description="A list of specific text replacements for this section. Must be empty if needs_suggestion is false."
    )


class CoreAnalysisResponse(BaseModel):
    status: str = "success"
    ats_breakdown: ATSScoreBreakdown
    missing_keywords: List[str]
    structural_feedback: List[str]


class SectionReviewResponse(BaseModel):
    section_reviews: List[SectionReview]


class ResumeAnalysisResponse(BaseModel):
    status: str = "success"
    resume_text: str = ""  # Raw resume text passed through so the client can build an editable copy
    ats_breakdown: ATSScoreBreakdown
    missing_keywords: List[str]
    structural_feedback: List[str]
    section_reviews: List[SectionReview]


# ==========================================================================
# NLP-edit endpoint contracts (used by the "Edit using NLP" wizard step)
# ==========================================================================

class NlpEditRequest(BaseModel):
    original_point: str = Field(description="The original line/section as it exists in the resume")
    suggested_point: str = Field(description="The AI-suggested optimized rewrite")
    user_instruction: str = Field(description="The user's plain-English instruction for how they want it changed")


class NlpEditResponse(BaseModel):
    final_text: str = Field(description="The final bullet/section text after applying the user's instruction")