from typing import List, Dict, Any
from .models import AgentResponseContract

class ContextManager:
    """
    Steps 3 & 6: Data Slicing and Memory Write Formatting.
    Ensures lean, scoped context blocks are sent to individual agents.
    """
    def assemble_context(self, session_id: str, intents: List[str]) -> Dict[str, Any]:
        """Simulates querying the Gold layer of the Memory Agent for a scoped context slice."""
        mock_gold_store = {
            "target_role": "Data Engineer",
            "current_skills": ["Python", "SQL", "FastAPI"],
            "weak_topics": ["Databricks Delta Tables Tuning", "LangChain Aggregations"],
            "past_interview_scores": [72, 78]
        }
        
        scoped_context = {}
        # Scoped assembly rule: only attach data relevant to targeted intents
        if "interview" in intents or "skill_gap" in intents:
            scoped_context["weak_topics"] = mock_gold_store["weak_topics"]
            scoped_context["target_role"] = mock_gold_store["target_role"]
        if "learning" in intents or "skill_gap" in intents:
            scoped_context["current_skills"] = mock_gold_store["current_skills"]
            scoped_context["target_role"] = mock_gold_store["target_role"]
            
        return scoped_context

    def prepare_memory_updates(self, agents_output: List[AgentResponseContract]) -> List[Dict[str, Any]]:
        """Collects explicit state write updates out of all returned agent packages."""
        aggregated_writes = []
        for response in agents_output:
            for update in response.memory_updates:
                aggregated_writes.append({
                    "origin_agent": response.agent,
                    "target_key": update.get("key"),
                    "value": update.get("value")
                })
        return aggregated_writes