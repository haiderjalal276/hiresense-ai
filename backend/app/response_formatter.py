import os
from pathlib import Path

import warnings

with warnings.catch_warnings():
    warnings.simplefilter("ignore", FutureWarning)
    import google.generativeai as genai
from dotenv import load_dotenv


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
MODEL_NAME = "gemini-2.5-flash"
GEMINI_TIMEOUT_SECONDS = 30
FALLBACK_SUMMARY = (
    "This job matches some of your resume skills. "
    "Review the missing skills to improve your fit."
)


def format_job_match_summary(
    candidate_skills: dict, job: dict, skill_gap: dict
) -> str:
    load_dotenv(ENV_PATH)
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return FALLBACK_SUMMARY

    prompt = f"""
Write 2 to 3 simple sentences for a resume-job match.

Include:
- why the job matches the resume
- what the candidate is missing
- what to learn next

Candidate skills:
{candidate_skills}

Job:
Title: {job.get("title", "")}
Company: {job.get("company", "")}

Skill gap:
{skill_gap}
"""

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(
            prompt, request_options={"timeout": GEMINI_TIMEOUT_SECONDS}
        )
        summary = (response.text or "").strip()
        return summary or FALLBACK_SUMMARY
    except Exception:
        return FALLBACK_SUMMARY
