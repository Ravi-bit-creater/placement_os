from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from .models import LearningRoadmap
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from groq import APIConnectionError

class LearningLLMAnalyzer:
    def __init__(self):
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.2
        )
        self.structured_llm = self.llm.with_structured_output(LearningRoadmap)

        self.system_prompt = (
            "You are an elite Senior Technical Mentor and Educator.\n\n"
            "Your job is to build a COMPLETE, standalone curriculum to teach the candidate "
            "the 'Focus Area' skill from the ground up (or to an advanced level if gaps are given). "
            "The Focus Area is the subject of the roadmap — every schedule entry's 'topic' must be "
            "a real sub-topic of the Focus Area itself (e.g. if Focus Area is 'Python', topics should be "
            "things like 'Data structures & collections', 'Decorators & generators', 'Async I/O', etc. — "
            "NOT generic filler like 'Performance Optimization' or 'System Design' unless the Focus Area "
            "or the supplied Gaps explicitly call for that).\n\n"
            "If 'High Priority Gaps' are provided, treat them as ADDITIONAL topics to weave into the "
            "curriculum alongside core fundamentals — never as a replacement for teaching the Focus Area itself. "
            "If no gaps are provided, design the full core curriculum for the Focus Area unaided.\n\n"
            "You MUST produce EXACTLY {duration} schedule entries — no more, no fewer — each labeled "
            "sequentially using the requested granularity (e.g. '{plan_type_label} 1', '{plan_type_label} 2', "
            "... up to '{plan_type_label} {duration}').\n\n"
            "Focus strictly on hands-on, practical skills—no fluff. "
            "End the roadmap with a capstone project that uses everything covered."
        )

        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            ("user",
             "Focus Area (the subject to teach): {focus_area}\n\n"
             "Additional Gaps to Weave In (optional, may be empty): {gaps}\n\n"
             "Produce exactly {duration} entries, labeled '{plan_type_label} 1' through "
             "'{plan_type_label} {duration}'.")
        ])

        self.chain = self.prompt_template | self.structured_llm

    @retry(
        retry=retry_if_exception_type(APIConnectionError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True
    )
    def generate_roadmap(self, focus_area: str, gaps: list, duration: int = 5, plan_type: str = "day") -> LearningRoadmap:
        gaps_str = ", ".join(gaps) if gaps else "None — build the full core curriculum from the Focus Area alone."
        plan_type_label = plan_type.capitalize() if plan_type else "Day"

        return self.chain.invoke({
            "focus_area": focus_area,
            "gaps": gaps_str,
            "duration": duration,
            "plan_type_label": plan_type_label
        })