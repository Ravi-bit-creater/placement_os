import os
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uuid
import shutil
from pypdf import PdfReader
import docx2txt

from moa.engine import MasterOrchestratorEngine
from moa.models import UserInput

app = FastAPI(title="PlacementOS API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = MasterOrchestratorEngine()


def extract_text_from_file(path: str) -> str:
    """Same logic as the CLI's read_local_file(), reused here for uploads."""
    lower = path.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    elif lower.endswith((".docx", ".doc")):
        return docx2txt.process(path)
    else:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()


@app.post("/api/analyze")
async def analyze_pipeline(
    message: str = Form(...),
    session_id: str = Form(default_factory=lambda: str(uuid.uuid4())),
    duration: int = Form(None),
    plan_type: str = Form(None),
    resume: UploadFile = File(None),
    jd: UploadFile = File(None)
):
    resume_path = None
    jd_path = None
    try:
        file_payload = {}

        if resume:
            resume_path = f"temp_{resume.filename}"
            with open(resume_path, "wb") as buffer:
                shutil.copyfileobj(resume.file, buffer)
            # NEW: actually extract the text, don't just store the path
            file_payload["resume_text"] = extract_text_from_file(resume_path)
            print("=== EXTRACTED RESUME TEXT ===")
            print(file_payload["resume_text"][:500])
            print("=== LENGTH:", len(file_payload["resume_text"]))

        if jd:
            jd_path = f"temp_{jd.filename}"
            with open(jd_path, "wb") as buffer:
                shutil.copyfileobj(jd.file, buffer)
            # NEW: extract JD text too — it was being passed as a raw path before as well
            file_payload["jd"] = extract_text_from_file(jd_path)

        if duration is not None:
            file_payload["duration"] = duration
        if plan_type:
            file_payload["plan_type"] = plan_type

        user_input = UserInput(
            session_id=session_id,
            text_content=message,
            file_payload=file_payload if file_payload else None
        )

        response = orchestrator.execute_workflow(user_input)

        if resume_path and os.path.exists(resume_path):
            os.remove(resume_path)
        if jd_path and os.path.exists(jd_path):
            os.remove(jd_path)

        return {
            "status": "success",
            "session_id": response.session_id,
            "reports": response.output
        }

    except Exception as e:
        if resume_path and os.path.exists(resume_path):
            os.remove(resume_path)
        if jd_path and os.path.exists(jd_path):
            os.remove(jd_path)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def health_check():
    return {"status": "PlacementOS Backend is running!"}