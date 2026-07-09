from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class UserInput(BaseModel):
    session_id: str
    text_content: Optional[str] = None
    file_payload: Optional[Dict[str, Any]] = None

class IntentManifest(BaseModel):
    intents: List[str] = Field(
        description="List of target agents needed (e.g., 'resume', 'skill_gap', 'learning', 'interview')"
    )
    execution_mode: str = Field(
        description="How to execute the agents: 'single', 'sequential', or 'parallel'"
    )

class AgentResponseContract(BaseModel):
    agent: str
    status: str
    output: Dict[str, Any]
    memory_updates: List[Dict[str, Any]]

class OrchestratorResponse(BaseModel):
    session_id: str
    agent: str = "master_orchestrator"
    status: str = "success"
    output: Dict[str, Any]
    memory_updates: List[Dict[str, Any]]