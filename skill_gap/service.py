from .models import SkillGapResponse
from .analyzer import SkillGapLLMAnalyzer
from moa.models import AgentResponseContract

class SkillGapAgentService:
    def __init__(self):
        self.analyzer = SkillGapLLMAnalyzer()

    def process_task(self, missing_skills: list, target_jd: str = None) -> AgentResponseContract:
        # 1. Compute LLM analysis
        analysis_result: SkillGapResponse = self.analyzer.analyze(
            target_context=target_jd, 
            missing_skills=missing_skills
        )
        
        # 2. Extract highest priority gaps for the memory layer to pass to the Learning Agent later
        high_priority_gaps = [
            gap.skill_name for gap in analysis_result.analyzed_gaps 
            if gap.criticality.lower() == "high"
        ]

        # 3. Create memory update instructions
        memory_writes = [
            {"key": "profile.primary_focus", "value": analysis_result.primary_focus_area},
            {"key": "profile.high_priority_gaps", "value": high_priority_gaps}
        ]
        
        return AgentResponseContract(
            agent="skill_gap_agent",
            status="success",
            output=analysis_result.model_dump(),
            memory_updates=memory_writes
        )