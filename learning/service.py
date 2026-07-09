from .models import LearningRoadmap
from .analyzer import LearningLLMAnalyzer
from moa.models import AgentResponseContract

class LearningAgentService:
    def __init__(self):
        self.analyzer = LearningLLMAnalyzer()

    def process_task(self, focus_area: str, high_priority_gaps: list, duration: int = 5, plan_type: str = "day") -> AgentResponseContract:
        # Only used to supplement a curriculum, never to replace it.
        # Empty is fine — it just means "build the full core curriculum from focus_area".
        roadmap_result: LearningRoadmap = self.analyzer.generate_roadmap(
            focus_area=focus_area,
            gaps=high_priority_gaps or [],
            duration=duration,
            plan_type=plan_type
        )

        memory_writes = [
            {"key": "roadmap.active_plan", "value": roadmap_result.focus_area},
            {"key": "roadmap.capstone", "value": roadmap_result.capstone_project}
        ]

        return AgentResponseContract(
            agent="learning_agent",
            status="success",
            output=roadmap_result.model_dump(),
            memory_updates=memory_writes
        )