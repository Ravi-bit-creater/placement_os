from langchain_core.prompts import ChatPromptTemplate
from .models import (
    ResumeAnalysisResponse, ResumeAnalysisRequest,
    CoreAnalysisResponse, SectionReviewResponse
)
from langchain_groq import ChatGroq
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from groq import APIConnectionError

class ResumeLLMAnalyzer:
    def __init__(self):
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.2,
            max_tokens=4096
        )

        # --- Chain 1: ATS scoring, keywords, bullet rewrites ---
        self.core_llm = self.llm.with_structured_output(CoreAnalysisResponse)
        self.core_prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are an expert technical recruiter and ATS optimization engine.\n"
             "Analyze the candidate's resume text thoroughly. If a Target Job Description (JD) is provided, "
             "perform a detailed differential analysis to spot critical gaps.\n\n"
             "1. Calculate an ATS score breakdown across technical keywords, format, and metric optimization. ALL SCORES MUST BE ON A STRICT SCALE OF 0 TO 100 (e.g., output 85, not 8.5 or 8).\n"
             "2. Identify crucial missing industry tools, frameworks, or methodologies.\n"
             "3. Extract weak or descriptive sentences FROM THE ACTUAL RESUME TEXT and rewrite them into "
             "high-impact bullet points using action verbs. Only rewrite lines that genuinely "
             "exist in the resume — never invent a bullet that isn't there.\n"
             "CRITICAL CONSTRAINT: You are STRICTLY FORBIDDEN from generating or including any percentage values, the word 'percent', or the '%' symbol in your rewritten bullet points or feedback."),
            ("user", "Candidate Resume:\n{resume_text}\n\nTarget Job Description:\n{target_jd}")
        ])
        self.core_chain = self.core_prompt | self.core_llm

        # --- Chain 2: dedicated, focused section-by-section review ---
        self.section_llm = self.llm.with_structured_output(SectionReviewResponse)
        self.section_prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You review resumes section by section. You MUST ground every suggestion in the ACTUAL text "
             "given below — quote or closely paraphrase real company names, real project names, real "
             "certificate names, real dates from THIS resume. Never invent placeholder details "
             "(e.g. never say 'add the company name' if a company name is already present — instead say "
             "what's ACTUALLY missing or weak about that specific real entry).\n\n"
             "Step 1: List every section heading that literally appears in the resume below, in order, top "
             "to bottom (e.g. Professional Summary, Technical Skills, Professional Experience, Projects, "
             "Education, Certifications & Languages — but only ones that actually exist in THIS resume).\n"
             "Step 2: Produce exactly one section_reviews entry per heading found in Step 1. If the resume "
             "has 6 sections, output 6 entries — do not stop early, do not merge sections, do not omit any, "
             "including short ones near the bottom like Certifications or Languages.\n"
             "Step 3: For each entry, if there's a real, specific improvement referencing actual content, "
             "set needs_suggestion=true and describe it precisely. If the section is already strong, set "
             "needs_suggestion=false and use the exact required fallback text.\n\n"
             "CRITICAL CONSTRAINT: You are STRICTLY FORBIDDEN from using any percentage values, the word 'percent', or the '%' symbol anywhere in your suggestions or feedback."),
            ("user", "Full Resume Text:\n{resume_text}")
        ])
        self.section_chain = self.section_prompt | self.section_llm

    @retry(
        retry=retry_if_exception_type(APIConnectionError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True
    )
    def analyze(self, request: ResumeAnalysisRequest) -> ResumeAnalysisResponse:
        jd_context = request.target_jd if request.target_jd else "Not provided. Evaluate against general industry standards."

        core_result: CoreAnalysisResponse = self.core_chain.invoke({
            "resume_text": request.resume_text,
            "target_jd": jd_context
        })

        section_result: SectionReviewResponse = self.section_chain.invoke({
            "resume_text": request.resume_text
        })

        return ResumeAnalysisResponse(
            status="success",
            ats_breakdown=core_result.ats_breakdown,
            missing_keywords=core_result.missing_keywords,
            structural_feedback=core_result.structural_feedback,
            bullet_point_rewrites=core_result.bullet_point_rewrites,
            section_reviews=section_result.section_reviews
        )