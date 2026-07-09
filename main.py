import os
import uuid
from dotenv import load_dotenv

load_dotenv()   # must run BEFORE importing anything that touches ChatGroq

from pypdf import PdfReader
import docx2txt
from moa.models import UserInput
from moa.engine import MasterOrchestratorEngine
from moa.merger import ResponseMerger
from learning.service import LearningAgentService

# Define options mapping to agent pipelines
AGENT_OPTIONS = {
    "A": ("Resume Agent", ["resume"]),
    "B": ("Skill Gap Agent", ["resume", "skill_gap"]),
    "C": ("Learning Agent", ["learning"]),
    "D": ("Full Pipeline", ["resume", "skill_gap", "learning"]),
}


def read_local_file(file_path: str) -> str:
    normalized_path = file_path.strip().strip('"').strip("'")
    if not os.path.exists(normalized_path):
        raise FileNotFoundError(f"File not found: {normalized_path}")
    if normalized_path.lower().endswith('.pdf'):
        reader = PdfReader(normalized_path)
        return "\n".join([page.extract_text() for page in reader.pages if page.extract_text()])
    elif normalized_path.lower().endswith(('.docx', '.doc')):
        return docx2txt.process(normalized_path)
    else:
        with open(normalized_path, "r", encoding="utf-8") as f:
            return f.read()


def ask_plan_type_and_duration():
    """Shared prompt used by both Option B (handoff) and Option C for the learning roadmap shape."""
    plan_type = input(" └──> Choose the roadmap layout structure (day / week / month): ").strip().lower()
    while plan_type not in ("day", "week", "month"):
        plan_type = input("      Please enter exactly 'day', 'week', or 'month': ").strip().lower()

    while True:
        raw_duration = input(f" └──> How many {plan_type}s should the roadmap span? (e.g. 8): ").strip()
        if raw_duration.isdigit() and int(raw_duration) > 0:
            duration = int(raw_duration)
            break
        print("      Please enter a whole number.")

    return plan_type, duration


def run_option_b(engine: MasterOrchestratorEngine, session_id: str):
    """Resume + mandatory JD -> Skill Gap analysis -> optional handoff to Learning Agent."""
    file_path = input(" └──> Enter the path to your resume file: ").strip()
    text_content = read_local_file(file_path)

    jd_path = input(" └──> Enter the path to the Job Description file (required): ").strip()
    jd_text = read_local_file(jd_path)
    file_payload = {"jd": jd_text}

    # Step 1: run resume -> skill_gap sequentially so real missing keywords flow between them
    input_payload = UserInput(session_id=session_id, text_content=text_content, file_payload=file_payload)
    response = engine.execute_workflow(input_payload, forced_intents=["resume", "skill_gap"])

    print("\n--- Output: Skill Gap Analysis ---\n")
    print(response.output.get("narrative", ""))
    print("\n" + "=" * 60)

    # Step 2: offer to hand off to the Learning Agent using the REAL gaps just computed
    proceed = input("\n └──> Generate a learning roadmap based on these gaps? (y/n): ").strip().lower()
    if proceed == 'y':
        plan_type, duration = ask_plan_type_and_duration()

        # Pull the actual computed gap data out of step 1's memory_updates,
        # since the orchestrator's context store does not persist real state across calls yet.
        gap_state = {u["target_key"]: u["value"] for u in response.memory_updates}
        focus_area = gap_state.get("profile.primary_focus", "General Technical Skills")
        high_priority_gaps = gap_state.get("profile.high_priority_gaps", [])

        learning_response = LearningAgentService().process_task(
            focus_area=focus_area,
            high_priority_gaps=high_priority_gaps,
            duration=duration,
            plan_type=plan_type
        )
        merged = ResponseMerger().merge([learning_response])

        print("\n--- Output: Learning Roadmap ---\n")
        print(merged.get("narrative", ""))
        print("\n" + "=" * 60)


def run_placement_os_cli():
    engine = MasterOrchestratorEngine()
    session_id = str(uuid.uuid4())

    while True:
        print("\nSelect an agent to run:")
        for key, (label, _) in AGENT_OPTIONS.items():
            print(f"  {key}) {label}")
        print("  Q) Quit")

        choice = input("\nPlacementOS > ").strip().upper()
        if choice in ["Q", "EXIT", "QUIT"]:
            print("\nShutting down backend session safely. Goodbye!")
            break
        if choice not in AGENT_OPTIONS:
            print("[Error] Invalid choice. Please try again.")
            continue

        agent_label, intents = AGENT_OPTIONS[choice]

        # --- Option B has its own dedicated flow (mandatory JD + optional learning handoff) ---
        if choice == "B":
            run_option_b(engine, session_id)
            continue

        file_payload = None
        text_content = ""

        if choice == "C":
            skill = input(" └──> What skill or technology would you like a roadmap for?: ").strip()
            plan_type, duration = ask_plan_type_and_duration()
            text_content = skill
            file_payload = {"duration": duration, "plan_type": plan_type}
        else:
            # Resume & Full Pipeline workflows require document processing elements
            file_path = input(" └──> Enter the path to your resume file: ").strip()
            text_content = read_local_file(file_path)
            if input(" └──> Add Job Description? (y/n): ").lower() == 'y':
                jd_path = input("      └──> Path to JD file: ").strip()
                file_payload = {"jd": read_local_file(jd_path)}

        # Package and execute payload via the MOA workflow engine
        input_payload = UserInput(session_id=session_id, text_content=text_content, file_payload=file_payload)
        response = engine.execute_workflow(input_payload, forced_intents=intents)

        print(f"\n--- Output: {agent_label} ---\n")
        if isinstance(response.output, dict) and "narrative" in response.output:
            print(response.output.get("narrative"))
        else:
            import json
            print(json.dumps(response.output, indent=2))
        print("\n" + "=" * 60)


if __name__ == "__main__":
    run_placement_os_cli()