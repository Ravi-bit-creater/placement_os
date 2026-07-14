import os
import shutil
import tempfile
import uuid
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pypdf import PdfReader
import docx2txt

from moa.engine import MasterOrchestratorEngine
from moa.models import UserInput
from resume.analyzer import ResumeLLMAnalyzer
from resume.models import NlpEditRequest, NlpEditResponse
from resume.docx_editor import apply_edits_to_docx

app = FastAPI(title="PlacementOS API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = MasterOrchestratorEngine()

# Shared analyzer instance reused for the standalone NLP-edit endpoint so we
# don't spin up a new ChatGroq client on every wizard step.
_resume_analyzer = ResumeLLMAnalyzer()

# ==========================================================================
# NEW — Session-scoped storage for the ORIGINAL uploaded resume .docx.
# We keep this around after analysis (instead of deleting it immediately)
# so the edit wizard can later re-open the exact same file and apply
# approved edits in-place, preserving the user's original formatting.
# ==========================================================================
RESUME_STORE_DIR = Path(tempfile.gettempdir()) / "placementos_resumes"
RESUME_STORE_DIR.mkdir(exist_ok=True)


def _stored_resume_path(session_id: str) -> Path:
    return RESUME_STORE_DIR / f"{session_id}.docx"


def _stored_output_path(session_id: str) -> Path:
    return RESUME_STORE_DIR / f"{session_id}_updated.docx"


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
            # Actually extract the text, don't just store the path
            file_payload["resume_text"] = extract_text_from_file(resume_path)
            print("=== EXTRACTED RESUME TEXT ===")
            print(file_payload["resume_text"][:500])
            print("=== LENGTH:", len(file_payload["resume_text"]))

            # NEW — persist a copy of the original .docx for this session so
            # the edit wizard can later export a formatted, edited version of
            # THIS exact file rather than a plain-text reconstruction.
            if resume_path.lower().endswith(".docx"):
                shutil.copyfile(resume_path, _stored_resume_path(session_id))

        if jd:
            jd_path = f"temp_{jd.filename}"
            with open(jd_path, "wb") as buffer:
                shutil.copyfileobj(jd.file, buffer)
            # Extract JD text too — it was being passed as a raw path before as well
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


# ==========================================================================
# NLP-edit endpoint, used by the frontend "Edit Resume" wizard's
# option (b): "Edit using NLP". The user types a plain-English instruction
# for a specific suggestion point, and this rewrites it accordingly.
# ==========================================================================

class NlpEditApiRequest(BaseModel):
    original_point: str
    suggested_point: str
    user_instruction: str


@app.post("/api/nlp-edit")
async def nlp_edit(payload: NlpEditApiRequest):
    try:
        request = NlpEditRequest(
            original_point=payload.original_point,
            suggested_point=payload.suggested_point,
            user_instruction=payload.user_instruction
        )
        result: NlpEditResponse = _resume_analyzer.nlp_edit(request)
        return {"status": "success", "final_text": result.final_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================================================
# NEW — Export the edited resume as a real .docx, replicating the original
# uploaded file's formatting/design. Requires the session's original upload
# to have been a .docx (stored during /api/analyze).
# ==========================================================================

class ExportEditItem(BaseModel):
    original: str
    final: str


class ExportDocxRequest(BaseModel):
    session_id: str
    edits: list[ExportEditItem]


@app.post("/api/export-resume-docx")
async def export_resume_docx(payload: ExportDocxRequest):
    original_path = _stored_resume_path(payload.session_id)
    if not original_path.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                "Original resume .docx not found for this session. "
                "Docx export is only available when the uploaded resume "
                "was a .docx file — try re-running the analysis with a "
                ".docx upload."
            )
        )

    output_path = _stored_output_path(payload.session_id)
    edits_as_dicts = [{"original": e.original, "final": e.final} for e in payload.edits]

    try:
        summary = apply_edits_to_docx(original_path, edits_as_dicts, output_path)
        print("=== DOCX EXPORT SUMMARY ===")
        print("Applied in-place:", len(summary["applied"]))
        print("Appended as notes:", len(summary["unmatched"]))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return FileResponse(
        path=str(output_path),
        filename="updated_resume.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


@app.get("/")
def health_check():
    return {"status": "PlacementOS Backend is running!"}