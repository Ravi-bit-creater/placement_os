from .models import ResumeAnalysisRequest, ResumeAnalysisResponse, NlpEditRequest, NlpEditResponse
from .analyzer import ResumeLLMAnalyzer
from moa.models import AgentResponseContract


class ResumeAgentService:
    """
    Main boundary worker executing the Resume parsing pipeline.
    """
    def __init__(self):
        self.analyzer = ResumeLLMAnalyzer()

    def process_task(self, resume_text: str, target_jd: str = None) -> AgentResponseContract:
        # 1. Package internally valid request
        request = ResumeAnalysisRequest(resume_text=resume_text, target_jd=target_jd)

        # 2. Compute LLM analysis metrics
        analysis_result: ResumeAnalysisResponse = self.analyzer.analyze(request)

        # 3. Translate analytical response data directly into the system's memory contract
        memory_writes = [
            {"key": "resume.ats_score", "value": analysis_result.ats_breakdown.overall_score},
            {"key": "resume.missing_keywords", "value": analysis_result.missing_keywords},
            {"key": "resume.structural_feedback", "value": analysis_result.structural_feedback}
        ]

        return AgentResponseContract(
            agent="resume_agent",
            status="success",
            output=analysis_result.model_dump(),
            memory_updates=memory_writes
        )

    def process_nlp_edit(self, original_point: str, suggested_point: str, user_instruction: str) -> NlpEditResponse:
        """
        NEW — supports the frontend 'Edit resume' wizard's option (b):
        rewrites a single suggestion point according to a free-text user instruction.
        """
        request = NlpEditRequest(
            original_point=original_point,
            suggested_point=suggested_point,
            user_instruction=user_instruction
        )
        return self.analyzer.nlp_edit(request)