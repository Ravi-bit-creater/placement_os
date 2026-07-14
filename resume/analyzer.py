import re
import logging
from langchain_core.prompts import ChatPromptTemplate
from .models import (
    ResumeAnalysisResponse, ResumeAnalysisRequest,
    CoreAnalysisResponse, SectionReviewResponse,
    NlpEditRequest, NlpEditResponse
)
from langchain_groq import ChatGroq
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from groq import APIConnectionError

logger = logging.getLogger(__name__)

# Matches common bullet markers at the start of a line: -, *, •, or a
# leading digit like "1." — good enough as a rough proxy for "how many
# distinct points does this section look like it has".
_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.MULTILINE)


class ResumeLLMAnalyzer:
    def __init__(self):
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.2,
            max_tokens=4096
        )

        # --- Chain 1: ATS scoring and keywords ---
        self.core_llm = self.llm.with_structured_output(CoreAnalysisResponse)
        self.core_prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are an expert technical recruiter and ATS optimization engine.\n"
             "Analyze the candidate's resume text thoroughly. If a Target Job Description (JD) is provided, "
             "perform a detailed differential analysis to spot critical gaps.\n\n"
             "1. Calculate an ATS score breakdown across technical keywords, format, and metric optimization. ALL SCORES MUST BE ON A STRICT SCALE OF 0 TO 100.\n"
             "2. Identify crucial missing industry tools, frameworks, or methodologies."),
            ("user", "Candidate Resume:\n{resume_text}\n\nTarget Job Description:\n{target_jd}")
        ])
        self.core_chain = self.core_prompt | self.core_llm

        # --- Chain 2: dedicated, focused section-by-section review ---
        self.section_llm = self.llm.with_structured_output(SectionReviewResponse)
        self.section_prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You review resumes section by section. You must optimize and rewrite weak content section-by-section.\n\n"
             "Step 1: List every section heading that literally appears in the resume below, in order, top to bottom.\n"
             "Step 2: Produce exactly one section_reviews entry per heading found in Step 1.\n"
             "Step 3: For sections containing multiple distinct points, bullets, or entries (e.g. multiple projects, "
             "multiple jobs, multiple bullet points under one heading), you MUST evaluate EACH point independently, one "
             "at a time. Do not skip any point and do not merge multiple points into a single edit. If a section has "
             "5 bullet points and 3 of them are weak, you must return 3 separate edits — one per weak point. Points "
             "that are already strong should simply be left out of the edits array (do not force an edit onto strong points).\n"
             "Step 4: If a section needs improvement, set needs_suggestion=true. Inside the 'edits' array, create an "
             "entry for EACH weak point or phrase that needs fixing. For each edit, the 'original' text MUST be an "
             "exact literal quote from the resume so it can be text-matched.\n"
             "Step 5: If the section is already strong, set needs_suggestion=false and leave the 'edits' array completely empty.\n\n"
             "CRITICAL CONSTRAINT: You are STRICTLY FORBIDDEN from using any percentage values, the word 'percent', or the '%' symbol anywhere in your suggestions or feedback."),
            ("user", "Full Resume Text:\n{resume_text}")
        ])
        self.section_chain = self.section_prompt | self.section_llm

        # --- Chain 3: NLP-driven single-point edit ---
        self.nlp_edit_llm = self.llm.with_structured_output(NlpEditResponse)
        self.nlp_edit_prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You edit a single resume point or section note based on the user's plain-English "
             "instruction. You are given the ORIGINAL line from the resume, the AI-SUGGESTED optimized "
             "rewrite, and the USER'S INSTRUCTION for how they actually want it changed.\n"
             "Produce ONE final piece of text that satisfies the user's instruction, staying grounded in "
             "the real facts from the original line.\n"
             "CRITICAL CONSTRAINT: Do not use any percentage values, the word 'percent', or the '%' symbol.\n"
             "Return ONLY the final text in the final_text field — no preamble, no quotes, no labels."),
            ("user",
             "ORIGINAL:\n{original_point}\n\nAI-SUGGESTED:\n{suggested_point}\n\nUSER INSTRUCTION:\n{user_instruction}")
        ])
        self.nlp_edit_chain = self.nlp_edit_prompt | self.nlp_edit_llm

    # ----------------------------------------------------------------
    # Validation helper (not a hard failure — just visibility into
    # whether the LLM is silently dropping points on a run).
    # ----------------------------------------------------------------
    def _log_edit_count_warnings(self, resume_text: str, section_result: SectionReviewResponse) -> None:
        """
        Rough sanity check: for each section, count bullet-like lines in the
        raw resume text under that heading and compare against how many
        edits actually came back. Logs a warning (never raises) if the
        edit count looks suspiciously low relative to the apparent bullet
        count — useful during testing to catch the model consolidating or
        skipping points instead of reviewing each one independently.
        """
        # Split resume_text into per-section chunks using the same headings
        # the model reported, so we're comparing apples to apples.
        headings = [s.section for s in section_result.section_reviews]
        lines = resume_text.splitlines()

        # Build (start_line_idx, heading) pairs by finding each heading's
        # first literal occurrence in order. This is heuristic, not exact.
        heading_positions = []
        search_from = 0
        for heading in headings:
            idx = resume_text.find(heading, search_from)
            if idx == -1:
                idx = resume_text.find(heading)
            heading_positions.append(idx)
            if idx != -1:
                search_from = idx + len(heading)

        for i, review in enumerate(section_result.section_reviews):
            start = heading_positions[i]
            end = heading_positions[i + 1] if i + 1 < len(heading_positions) and heading_positions[i + 1] != -1 else len(resume_text)
            if start == -1:
                logger.warning(
                    "Edit-count check: could not locate section '%s' in resume_text; skipping bullet count comparison.",
                    review.section
                )
                continue

            section_chunk = resume_text[start:end]
            bullet_count = len(_BULLET_LINE_RE.findall(section_chunk))
            edit_count = len(review.edits)

            if review.needs_suggestion and bullet_count >= 2 and edit_count < max(1, bullet_count // 2):
                logger.warning(
                    "Edit-count check: section '%s' looks like it has ~%d bullet points but only %d "
                    "edit(s) were returned. The model may be consolidating or skipping weak points.",
                    review.section, bullet_count, edit_count
                )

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

        # Non-blocking sanity check — logs only, never raises or alters output.
        try:
            self._log_edit_count_warnings(request.resume_text, section_result)
        except Exception:
            logger.exception("Edit-count validation check itself failed; continuing without it.")

        return ResumeAnalysisResponse(
            status="success",
            resume_text=request.resume_text,
            ats_breakdown=core_result.ats_breakdown,
            missing_keywords=core_result.missing_keywords,
            structural_feedback=core_result.structural_feedback,
            section_reviews=section_result.section_reviews
        )

    @retry(
        retry=retry_if_exception_type(APIConnectionError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True
    )
    def nlp_edit(self, request: NlpEditRequest) -> NlpEditResponse:
        result: NlpEditResponse = self.nlp_edit_chain.invoke({
            "original_point": request.original_point,
            "suggested_point": request.suggested_point,
            "user_instruction": request.user_instruction
        })
        return result