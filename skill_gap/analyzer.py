from langchain_core.prompts import ChatPromptTemplate
from .models import SkillGapResponse
from langchain_groq import ChatGroq

class SkillGapLLMAnalyzer:
    """
    Core engine leveraging Gemini to categorize and prioritize 
    missing technical skills identified by the Resume Agent.
    """
    def __init__(self):
        self.llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0.2
)
        self.structured_llm = self.llm.with_structured_output(SkillGapResponse)

        self.system_prompt = (
            "You are an expert Technical Career Coach and Learning Strategist.\n"
            "You will be provided with a candidate's target job description context and a list of 'missing keywords' "
            "that were identified by an ATS parsing agent.\n\n"
            "Your task is to:\n"
            "1. Analyze each missing keyword and categorize it.\n"
            "2. Determine its 'criticality' (High, Medium, Low) based on standard industry expectations for the target role.\n"
            "3. Identify the overarching 'primary_focus_area' the candidate must master to become competitive.\n"
            "4. Estimate the total hours required to bridge the High-priority gaps.\n\n"
            "Return the data strictly conforming to the requested JSON schema."
        )

        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            ("user", "Target Role/Context: {target_context}\n\nIdentified Missing Skills: {missing_skills}")
        ])

        self.chain = self.prompt_template | self.structured_llm

    def analyze(self, target_context: str, missing_skills: list) -> SkillGapResponse:
        skills_str = ", ".join(missing_skills) if missing_skills else "None explicitly provided. Infer based on standard requirements."
        context_str = target_context if target_context else "General Tech Industry Standards."
        
        return self.chain.invoke({
            "target_context": context_str,
            "missing_skills": skills_str
        })