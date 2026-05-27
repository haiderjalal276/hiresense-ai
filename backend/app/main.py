from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import re

from app.classifier import MODEL_NOT_TRAINED_MESSAGE, predict_category
from app.job_api import search_jobs
from app.matcher import calculate_job_match, flatten_skills
from app.resume_parser import extract_text_from_upload
from app.skill_extractor import extract_skills_with_source


app = FastAPI(title="HireSense Backend MVP")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def health_check():
    return {"message": "HireSense backend is running."}


@app.get("/health")
def health():
    return {"status": "ok", "service": "HireSense Backend"}


@app.post("/analyze-resume")
async def analyze_resume(
    file: UploadFile = File(...),
    include_jobs: bool = Form(False),
    location: str = Form(""),
):
    try:
        await file.seek(0)
        resume_text, file_type = extract_text_from_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        prediction_result = predict_category(resume_text)
    except FileNotFoundError:
        prediction_result = {
            "predicted_category": MODEL_NOT_TRAINED_MESSAGE,
            "top_predictions": [],
        }

    skill_result = extract_skills_with_source(resume_text)
    skills = skill_result["skills"]

    response = {
        "filename": file.filename,
        "file_type": file_type,
        "text_length": len(resume_text),
        "preview_text": resume_text[:500],
        "predicted_category": prediction_result["predicted_category"],
        "top_predictions": prediction_result["top_predictions"],
        "skills_source": skill_result["skills_source"],
        "skills": skills,
    }

    if include_jobs:
        job_results = _build_job_recommendations(
            prediction_result["predicted_category"], skills, location
        )
        response.update(job_results)

    return response


def _build_job_recommendations(
    predicted_category: str, candidate_skills: dict, location: str
) -> dict:
    job_search_query = _build_job_search_query(predicted_category, candidate_skills)
    job_search_result = search_jobs(job_search_query, location)
    recommended_jobs = []

    for job in job_search_result["jobs"]:
        match_result = calculate_job_match(
            candidate_skills,
            job.get("description", ""),
            predicted_category=predicted_category,
            job_title=job.get("title", ""),
        )
        summary = _build_match_summary(match_result["match_percentage"])
        recommended_job = _build_recommended_job(job, match_result, summary)
        recommended_jobs.append(recommended_job)

    recommended_jobs.sort(key=lambda job: job["match_percentage"], reverse=True)

    return {
        "job_search_query": job_search_query,
        "job_api_url": job_search_result.get("url"),
        "job_api_params": job_search_result.get("params", {}),
        "job_api_attempted_urls": job_search_result.get("attempted_urls", []),
        "job_api_error": job_search_result["error"],
        "recommended_jobs_count": len(recommended_jobs),
        "recommended_jobs": recommended_jobs,
    }


def _build_recommended_job(job: dict, match_result: dict, summary: str) -> dict:
    return {
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "source": job.get("source", ""),
        "apply_link": job.get("apply_link", ""),
        "match_percentage": match_result["match_percentage"],
        "matched_skills": match_result["matched_skills"],
        "possible_missing_skills": match_result["possible_missing_skills"],
        "skill_overlap_score": match_result["skill_overlap_score"],
        "category_score": match_result["category_score"],
        "semantic_score": match_result["semantic_score"],
        "summary": summary,
    }


def _build_match_summary(match_percentage: float) -> str:
    if match_percentage >= 75:
        return "This job is a strong match based on your resume skills and job description."

    if match_percentage >= 50:
        return "This job is a moderate match. You have some relevant skills, but should improve the missing areas."

    return "This job is a lower match based on your current resume. Consider improving the missing skills before applying."


def _build_job_search_query(predicted_category: str, skills: dict) -> str:
    query_parts = []

    role = _find_role_like_skill(skills)
    if role:
        query_parts.append(role)

    category = _clean_category(predicted_category)
    if category:
        query_parts.append(category)

    for skill in _rank_query_skills(skills):
        clean_skill = _clean_query_skill(skill)
        if clean_skill and clean_skill.lower() not in {
            part.lower() for part in query_parts
        }:
            query_parts.append(clean_skill)

        if len(query_parts) >= 4:
            break

    return " ".join(query_parts).strip() or "resume jobs"


def _clean_category(predicted_category: str) -> str:
    if not predicted_category or predicted_category.startswith("Model not trained"):
        return ""

    return predicted_category.replace("-", " ").strip()


def _find_role_like_skill(skills: dict) -> str:
    role_words = {
        "manager",
        "accountant",
        "analyst",
        "developer",
        "engineer",
        "specialist",
        "assistant",
        "advisor",
        "consultant",
        "administrator",
        "coordinator",
        "technician",
        "officer",
        "representative",
    }

    for skill in flatten_skills(skills)[:8]:
        clean_skill = _clean_query_skill(skill)
        words = clean_skill.lower().split()

        if 1 <= len(words) <= 4 and any(word in role_words for word in words):
            return clean_skill

    return ""


def _rank_query_skills(skills: dict) -> list[str]:
    ranked = []
    preferred_keys = ["domain_skills", "tools", "technical_skills", "frameworks"]

    for key in preferred_keys:
        values = skills.get(key, []) if isinstance(skills, dict) else []
        if isinstance(values, list):
            ranked.extend(values)

    return ranked


def _clean_query_skill(skill: str) -> str:
    clean_skill = re.sub(r"[^A-Za-z0-9+#./ -]", " ", str(skill))
    clean_skill = re.sub(r"\s+", " ", clean_skill).strip()

    replacements = {
        "Professional Summary Skills": "",
        "Professional Summary": "",
        "Summary Skills": "",
        "Professional": "",
        "Summary": "",
        "Skills": "",
    }
    for old, new in replacements.items():
        clean_skill = clean_skill.replace(old, new).strip()

    words = clean_skill.split()
    noisy_words = {
        "and",
        "client",
        "clients",
        "city",
        "company",
        "current",
        "development",
        "documentation",
        "education",
        "expand",
        "experience",
        "filing",
        "forms",
        "goal",
        "highlights",
        "human",
        "name",
        "order",
        "procedure",
        "resources",
        "state",
        "summary",
        "utilize",
        "years",
        "excellent",
        "strong",
        "inventory",
        "reconciling",
    }
    noisy_phrases = (
        "my goal",
        "to utilize",
        "in order",
        "expand on",
        "experience and education",
        "company name",
        "city state",
        "daily functions",
        "manage the",
        "excellent customer service",
    )

    lowered = clean_skill.lower()
    if any(phrase in lowered for phrase in noisy_phrases):
        return ""

    useful_words = [word for word in words if word.lower() not in noisy_words]
    if not useful_words:
        return ""

    if len(useful_words) > 4:
        return ""

    return " ".join(useful_words)
