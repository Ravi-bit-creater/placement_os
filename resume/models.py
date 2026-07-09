from pydantic import BaseModel, Field
from typing import List, Optional

class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(description="Raw text content parsed from the candidate's resume")
    target_jd: Optional[str] = Field(default=None, description="Optional job description text to cross-match against")

class ATSScoreBreakdown(BaseModel):
    overall_score: int
    keyword_match_score: int
    formatting_score: int
    impact_metrics_score: int

class BulletRewrite(BaseModel):
    original: str
    rewritten: str
    justification: str

class SectionReview(BaseModel):
    section: str = Field(description="Exact section heading as it appears in the resume")
    needs_suggestion: bool
    suggestion: str = Field(description=(
        "Must quote or closely reference actual real content from THIS resume's section — real company names, "
        "real project names, real certificate names — never invented placeholders. "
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

# Combined shape returned to the rest of the app — unchanged from the outside
class ResumeAnalysisResponse(BaseModel):
    status: str = "success"
    ats_breakdown: ATSScoreBreakdown
    missing_keywords: List[str]
    structural_feedback: List[str]
    bullet_point_rewrites: List[BulletRewrite]
    section_reviews: List[SectionReview]