from collections import defaultdict, deque
import io
import logging
import os
import re
import sys
import time

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pypdf import PdfReader
import uvicorn

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("apex_resume_studio")

# Add the parent directory to the path to import from modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.jd_fetcher import jd_fetcher
from modules.ats_emulator import ATSEmulator
from modules.skill_analyzer import skill_analyzer
from modules.resume_rewriter import resume_rewriter
from modules.project_recommender import project_recommender
from modules.course_aggregator import course_aggregator
from modules.interview_prep import interview_coach
from modules.authenticity_checker import authenticity_checker
from modules.soft_skill_analyzer import soft_skill_analyzer
from modules.heatmap_generator import heatmap_generator
from modules.github_analyzer import github_analyzer
from modules.student_mode import student_coach
from modules.linkedin_sync import linkedin_sync

MAX_UPLOAD_SIZE_BYTES = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024)))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "50"))
MAX_EXTRACTED_TEXT_CHARS = int(os.getenv("MAX_EXTRACTED_TEXT_CHARS", "100000"))
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "30"))
GITHUB_USERNAME_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$")

DEFAULT_ALLOWED_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", DEFAULT_ALLOWED_ORIGINS).split(",")
    if origin.strip()
]

ats_emulator = ATSEmulator()
_rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)

app = FastAPI(
    title="Apex Resume Studio API",
    version="3.0.0",
    docs_url="/docs" if os.getenv("ENABLE_API_DOCS", "false").lower() == "true" else None,
    redoc_url=None,
)

# Configure CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    # Sliding-window per-IP rate limiting (exempt health check)
    if RATE_LIMIT_PER_MINUTE > 0 and request.url.path != "/api/status":
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - 60.0
        bucket = _rate_limit_buckets[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_PER_MINUTE:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again shortly."},
                headers={"Retry-After": "60"},
            )
        bucket.append(now)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Cache-Control"] = "no-store"
    return response


class JDRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=2048)


async def extract_pdf_text(file: UploadFile) -> str:
    """Validate PDF upload (extension, size, magic bytes, page cap) and extract text."""
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"PDF exceeds maximum allowed size of {MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF file content.")

    try:
        pdf_reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        logger.warning("Failed to parse uploaded PDF: %s", type(exc).__name__)
        raise HTTPException(status_code=400, detail="Could not parse the uploaded PDF.")

    if len(pdf_reader.pages) > MAX_PDF_PAGES:
        raise HTTPException(
            status_code=400,
            detail=f"PDF exceeds maximum allowed page count of {MAX_PDF_PAGES}.",
        )

    parts: list[str] = []
    total_chars = 0
    for page in pdf_reader.pages:
        page_text = page.extract_text()
        if page_text:
            remaining = MAX_EXTRACTED_TEXT_CHARS - total_chars
            if remaining <= 0:
                break
            snippet = page_text[:remaining]
            parts.append(snippet)
            total_chars += len(snippet)

    text = "\n".join(parts).strip()
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract any text from the PDF.")

    return text


@app.get("/api/status")
def get_status():
    has_key = bool(os.getenv("NVIDIA_API_KEY"))
    return {
        "status": "online",
        "ai_engine": "online",
        "database": "connected",
        "has_nim_key": has_key,
    }


@app.post("/api/fetch-jd")
def fetch_jd(request: JDRequest):
    try:
        jd_text = jd_fetcher.fetch_from_url(request.url)
        if jd_text:
            return {"success": True, "text": jd_text}
        raise HTTPException(status_code=400, detail="Could not extract job description from the provided URL.")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.warning("Failed to fetch JD: %s", type(e).__name__)
        raise HTTPException(status_code=400, detail="Failed to fetch job description from the provided URL.")


@app.post("/api/analyze-resume")
async def analyze_resume(file: UploadFile = File(...)):
    text = await extract_pdf_text(file)
    try:
        # Run ATS Emulator (Defaulting to Google for generic tech screening)
        ats_results = ats_emulator.simulate_scan(text, "Google")

        # Run Skill Analyzer (mocking some found skills for now based on ATS results)
        found_skills = ats_results.get("found_keywords", [])
        if not found_skills:
            mock_keywords = ["Python", "React", "JavaScript", "SQL", "Git"]
            found_skills = [k for k in mock_keywords if k.lower() in text.lower()]

        proficiency = skill_analyzer.analyze_proficiency(text, found_skills)

        return {
            "success": True,
            "filename": os.path.basename(file.filename or "resume.pdf"),
            "ats_score": ats_results.get("score", 0),
            "status": ats_results.get("status", "Unknown"),
            "feedback": ats_results.get("feedback", []),
            "length_status": ats_results.get("length_status", "Unknown"),
            "found_keywords": found_skills,
            "missing_keywords": ats_results.get("missing_keywords", []),
            "proficiency": proficiency,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to analyze resume")
        raise HTTPException(status_code=500, detail="Failed to analyze resume.")


@app.post("/api/optimize-resume")
async def optimize_resume(
    file: UploadFile = File(...),
    target_role: str = Form(..., min_length=1, max_length=120),
    jd_text: str = Form("", max_length=20000),
):
    text = await extract_pdf_text(file)
    try:
        summary = resume_rewriter.generate_tailored_summary(text, jd_text if jd_text else target_role)
        rewritten_experience = resume_rewriter.rewrite_section(text, target_role)

        return {
            "success": True,
            "tailored_summary": summary,
            "rewritten_experience": rewritten_experience,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to optimize resume")
        raise HTTPException(status_code=500, detail="Failed to optimize resume.")


@app.post("/api/recommend-projects")
async def recommend_projects(file: UploadFile = File(...)):
    text = await extract_pdf_text(file)
    try:
        ats_results = ats_emulator.simulate_scan(text, "Google")
        missing_skills = ats_results.get("missing_keywords", [])

        if not missing_skills:
            missing_skills = ["Docker", "Kubernetes", "GraphQL", "Redis"]

        projects = project_recommender.get_recommendations(missing_skills)

        return {
            "success": True,
            "projects": projects,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to generate project recommendations")
        raise HTTPException(status_code=500, detail="Failed to generate project recommendations.")


@app.post("/api/learning-path")
async def get_learning_path(file: UploadFile = File(...)):
    text = await extract_pdf_text(file)
    try:
        ats_results = ats_emulator.simulate_scan(text, "Google")
        missing_skills = ats_results.get("missing_keywords", [])

        if not missing_skills:
            missing_skills = ["System Design", "Cloud Architecture", "Advanced React"]

        roadmap = course_aggregator.get_learning_path(missing_skills)

        return {
            "success": True,
            "roadmap": roadmap,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to generate learning path")
        raise HTTPException(status_code=500, detail="Failed to generate learning path.")


@app.post("/api/generate-questions")
async def generate_questions(
    file: UploadFile = File(...),
    target_role: str = Form(..., min_length=1, max_length=120),
    difficulty: str = Form(..., min_length=1, max_length=50),
):
    text = await extract_pdf_text(file)
    try:
        ats_results = ats_emulator.simulate_scan(text, "Google")
        found_skills = ats_results.get("found_keywords", [])

        if not found_skills:
            found_skills = ["Python", "Problem Solving", "Communication"]

        questions = interview_coach.generate_questions(target_role, found_skills, difficulty)

        return {
            "success": True,
            "questions": questions,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to generate questions")
        raise HTTPException(status_code=500, detail="Failed to generate questions.")


@app.post("/api/model-answer")
async def get_model_answer(question: str = Form(..., min_length=3, max_length=1000)):
    try:
        answer = interview_coach.get_model_answer(question)
        return {
            "success": True,
            "answer": answer,
        }
    except Exception:
        logger.exception("Failed to generate model answer")
        raise HTTPException(status_code=500, detail="Failed to generate model answer.")


@app.post("/api/intelligence-suite")
async def get_intelligence_suite(file: UploadFile = File(...)):
    text = await extract_pdf_text(file)
    try:
        authenticity = authenticity_checker.analyze_claims(text)
        soft_skills = soft_skill_analyzer.analyze(text)
        heatmap_df = heatmap_generator.generate_section_analysis(text)
        heatmap_data = heatmap_df.to_dict(orient="records")

        return {
            "success": True,
            "authenticity": authenticity,
            "soft_skills": soft_skills,
            "heatmap": heatmap_data,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to run intelligence suite")
        raise HTTPException(status_code=500, detail="Failed to run intelligence suite.")


@app.post("/api/github-analyze")
async def github_analyze(username: str = Form(..., min_length=1, max_length=39)):
    clean_username = username.strip()
    if not GITHUB_USERNAME_RE.match(clean_username):
        raise HTTPException(status_code=400, detail="Invalid GitHub username format.")
    try:
        data = github_analyzer.analyze_profile(clean_username)
        if data.get("error"):
            return {"success": False, "detail": data["error"]}

        return {
            "success": True,
            "data": data,
        }
    except Exception:
        logger.exception("Failed to analyze GitHub profile")
        raise HTTPException(status_code=500, detail="Failed to analyze GitHub profile.")


@app.post("/api/student-audit")
async def get_student_audit(file: UploadFile = File(...)):
    text = await extract_pdf_text(file)
    try:
        audit_data = student_coach.analyze_fresher_potential(text)

        return {
            "success": True,
            "data": audit_data,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to run student audit")
        raise HTTPException(status_code=500, detail="Failed to run student audit.")


@app.post("/api/linkedin-sync")
async def run_linkedin_sync(
    resume_file: UploadFile = File(...),
    linkedin_file: UploadFile = File(...),
):
    resume_text = await extract_pdf_text(resume_file)
    linkedin_text = await extract_pdf_text(linkedin_file)
    try:
        sync_data = linkedin_sync.compare_profiles(resume_text, linkedin_text)

        return {
            "success": True,
            "data": sync_data,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to run LinkedIn sync")
        raise HTTPException(status_code=500, detail="Failed to run LinkedIn sync.")


@app.post("/api/ats-simulate")
async def run_ats_simulate(
    file: UploadFile = File(...),
    target_company: str = Form(..., min_length=1, max_length=100),
):
    text = await extract_pdf_text(file)
    try:
        result = ats_emulator.simulate_scan(text, target_company)

        return {
            "success": True,
            "data": result,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to run ATS simulation")
        raise HTTPException(status_code=500, detail="Failed to run ATS simulation.")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("UVICORN_RELOAD", "false").lower() == "true",
    )
