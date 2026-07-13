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

class BulletRewrite(BaseModel):
    original: str
    rewritten: str = Field(description="The rewritten bullet point. STRICT RULE: DO NOT use any percentage values or the '%' sign in this string.")
    justification: str

class SectionReview(BaseModel):
    section: str = Field(description="Exact section heading as it appears in the resume")
    needs_suggestion: bool
    suggestion: str = Field(description=(
        "Must quote or closely reference actual real content from THIS resume's section — real company names, "
        "real project names, real certificate names — never invented placeholders. "
        "STRICT RULE: DO NOT include any percentage values, percent signs (%), or metrics ending in percent. "
        "If needs_suggestion is False, must be exactly: 'No suggestion needed — this section is well-optimized.'"
    ))

class CoreAnalysisResponse(BaseModel):
    status: str = "success"
    ats_breakdown: ATSScoreBreakdown
    missing_keywords: List[str]
    structural_feedback: List[str]
    bullet_point_rewrites: List[BulletRewrite]

class SectionReviewResponse(BaseModel):
    section_reviews: List[SectionReview]

class ResumeAnalysisResponse(BaseModel):
    status: str = "success"
    ats_breakdown: ATSScoreBreakdown
    missing_keywords: List[str]
    structural_feedback: List[str]
    bullet_point_rewrites: List[BulletRewrite]
    section_reviews: List[SectionReview]