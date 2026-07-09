from typing import List, Dict, Any
from .models import UserInput, AgentResponseContract
from resume.service import ResumeAgentService
from skill_gap.service import SkillGapAgentService
from learning.service import LearningAgentService

# Instantiate the live specialist agent service modules once globally
resume_service = ResumeAgentService()
skill_gap_service = SkillGapAgentService()
learning_service = LearningAgentService()

# Mocking remaining Phase 1 specialist agent responses for backend isolation
def mock_interview_agent(user_input: UserInput, context: Dict[str, Any]) -> AgentResponseContract:
    return AgentResponseContract(
        agent="interview_agent",
        status="success",
        output={"score": 75, "evaluation": "Mock interview pending."},
        memory_updates=[]
    )

class AgentInvoker:
    """
    Step 4: Agent Invocation. Executes domain experts in isolation or pipes
    context downstream when running sequential pipelines.
    """
    def __init__(self):
        # Wire live production services and remaining mocks into the execution registry
        self.agent_registry = {
            "resume": lambda u, c: resume_service.process_task(
                resume_text=(u.file_payload or {}).get("resume_text", u.text_content),
                target_jd=u.file_payload.get("jd") if u.file_payload else None
            ),
            # Pulls missing keywords dynamically from the memory context populated by the resume agent
            "skill_gap": lambda u, c: skill_gap_service.process_task(
                missing_skills=c.get("resume.missing_keywords", []),
                target_jd=u.file_payload.get("jd") if u.file_payload else None
            ),
            # The Learning Agent pulls data that the Skill Gap agent just wrote to context!
           "learning": lambda u, c: learning_service.process_task(
            focus_area=c.get("profile.primary_focus") or u.text_content or "General Technical Skills",
            high_priority_gaps=c.get("profile.high_priority_gaps", []),
            duration=(u.file_payload or {}).get("duration", "5"),
            plan_type=(u.file_payload or {}).get("plan_type", "day")
        ),
            "interview": mock_interview_agent
        }

    def invoke_agents(
        self, intents: List[str], execution_mode: str, user_input: UserInput, context: Dict[str, Any]
    ) -> List[AgentResponseContract]:
        results = []
        
        if execution_mode == "sequential":
            # Pass data downstream through transient context updates
            for intent in intents:
                if intent in self.agent_registry:
                    agent_res = self.agent_registry[intent](user_input, context)
                    results.append(agent_res)
                    # Pipeline feeding: sync state back into local execution memory context
                    for update in agent_res.memory_updates:
                        context[update["key"]] = update["value"]
        else:
            for intent in intents:
                if intent in self.agent_registry:
                    results.append(self.agent_registry[intent](user_input, context))
                    
        return results