import os
from typing import Optional
from langchain_core.prompts import ChatPromptTemplate
from .models import IntentManifest
from langchain_groq import ChatGroq

class IntentClassifier:
    """
    Step 2: Intent Classification powered by Gemini. 
    Analyzes natural language queries semantically and maps them to agent routes.
    """
    def __init__(self):
        self.llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0.2
)
        # Enforce structured output formatting based on our Pydantic schema
        self.structured_llm = self.llm.with_structured_output(IntentManifest)
        
        self.system_prompt = (
            "You are the master orchestrator intent classifier for PlacementOS[cite: 26, 55].\n"
            "Your job is to parse the user's input request and determine which specialist agents need to be triggered[cite: 71].\n\n"
            "Available Specialist Agents:\n"
            "- 'resume': For resume checking, ATS scoring, building, or fixing CV details[cite: 71, 85].\n"
            "- 'skill_gap': For determining what skills are missing or what to learn next[cite: 71, 92].\n"
            "- 'learning': For roadmaps, schedules, study plans, or weekly milestones[cite: 75, 94].\n"
            "- 'interview': For mock interviews, interview prep, or reviewing interview answers[cite: 71, 105].\n\n"
            "Execution Mode Rules:\n"
            "- Use 'single' if only one agent is explicitly needed.\n"
            "- Use 'sequential' if multiple agents are chained together where one depends on another (e.g., prep complex pipelines, skill gaps leading to roadmaps).\n"
            "- Use 'parallel' if multiple agents can analyze the data independently at the same time.\n\n"
            "Output MUST strictly adhere to the provided schema structural format."
        )
        
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            ("user", "{user_input}")
        ])
        
        # Create the execution chain
        self.chain = self.prompt_template | self.structured_llm

    def classify(self, text_content: Optional[str]) -> IntentManifest:
        if not text_content or not text_content.strip():
            return IntentManifest(intents=["interview"], execution_mode="single")
            
        try:
            # Send context payload to Gemini for evaluation
            manifest = self.chain.invoke({"user_input": text_content})
            return manifest
        except Exception as e:
            print(f"[Classifier Error] LLM routing failed, falling back to default. Details: {e}")
            # Reliable safe fallback if API times out or hits limit bounds
            return IntentManifest(intents=["interview"], execution_mode="single")