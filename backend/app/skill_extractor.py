import json
import os
import re
from collections import Counter
from pathlib import Path

import warnings

with warnings.catch_warnings():
    warnings.simplefilter("ignore", FutureWarning)
    import google.generativeai as genai
from dotenv import load_dotenv


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
MAX_RESUME_CHARS = 8000
MODEL_NAME = "gemini-2.5-flash"
GEMINI_TIMEOUT_SECONDS = 30
EXPECTED_KEYS = [
    "technical_skills",
    "tools",
    "frameworks",
    "soft_skills",
    "certifications",
    "domain_skills",
]


def extract_skills(text: str) -> dict:
    return extract_skills_with_source(text)["skills"]


def extract_skills_with_source(text: str) -> dict:
    gemini_result = _extract_with_gemini(text, _build_resume_prompt)

    if _is_valid_skill_result(gemini_result):
        return {"skills": gemini_result, "skills_source": "gemini"}

    return {"skills": fallback_extract_skills(text), "skills_source": "fallback"}


def extract_job_skills(job_description: str) -> dict:
    return _extract_with_gemini(job_description, _build_job_prompt)


def _extract_with_gemini(text: str, prompt_builder) -> dict:
    load_dotenv(ENV_PATH)
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return {
            "error": "GEMINI_API_KEY is missing. Add it to backend/.env to enable skill extraction."
        }

    if not text or not text.strip():
        return _empty_skill_result()

    prompt = prompt_builder(text[:MAX_RESUME_CHARS])

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(
            prompt, request_options={"timeout": GEMINI_TIMEOUT_SECONDS}
        )
    except Exception as exc:
        return {
            "error": "Skill extraction failed while calling Gemini.",
            "details": _safe_exception_message(exc, api_key),
        }

    return _parse_skill_json(response.text)


def _build_resume_prompt(resume_text: str) -> str:
    return f"""
Extract skills from this resume text.

Rules:
- Return ONLY valid JSON.
- Do not wrap the JSON in markdown unless unavoidable.
- Do not use a predefined skill dictionary.
- Do not invent skills.
- Only extract skills, tools, frameworks, certifications, and domain knowledge actually found in the resume text.
- Use exactly these keys:
  technical_skills, tools, frameworks, soft_skills, certifications, domain_skills
- Each value must be a JSON array of strings.

Resume text:
{resume_text}
"""


def _build_job_prompt(job_description: str) -> str:
    return f"""
Extract required skills from this job description.

Rules:
- Return ONLY valid JSON.
- Do not wrap the JSON in markdown unless unavoidable.
- Do not use a predefined skill dictionary.
- Do not invent skills.
- Only extract skills clearly required or preferred in the job description.
- Use exactly these keys:
  technical_skills, tools, frameworks, soft_skills, certifications, domain_skills
- Each value must be a JSON array of strings.

Job description:
{job_description}
"""


def _parse_skill_json(raw_text: str) -> dict:
    cleaned_text = _remove_markdown_fence(raw_text or "")

    try:
        parsed = json.loads(cleaned_text)
    except json.JSONDecodeError:
        return {"error": "Skill extraction failed because Gemini returned invalid JSON."}

    if not isinstance(parsed, dict):
        return {"error": "Skill extraction failed because Gemini returned invalid JSON."}

    return {
        key: parsed.get(key, []) if isinstance(parsed.get(key, []), list) else []
        for key in EXPECTED_KEYS
    }


def fallback_extract_skills(text: str) -> dict:
    if not text or not text.strip():
        return _empty_skill_result()

    candidates = _extract_clean_resume_terms(text)
    cleaned_terms = _deduplicate_terms(candidates, limit=24)
    return {
        "technical_skills": cleaned_terms[:10],
        "tools": cleaned_terms[10:16],
        "frameworks": [],
        "soft_skills": [],
        "certifications": _extract_certification_terms(cleaned_terms),
        "domain_skills": cleaned_terms[16:24],
    }


def _extract_clean_resume_terms(text: str) -> list[str]:
    terms = []
    normalized_text = re.sub(r"\s+", " ", text)
    skill_section = _extract_skill_section(normalized_text)

    for item in re.split(r"[,;|]", skill_section):
        terms.append(item)

    terms.extend(_extract_role_terms(normalized_text))
    terms.extend(_extract_short_tool_terms(normalized_text))
    terms.extend(_extract_repeated_phrases(normalized_text))
    return terms


def _extract_skill_section(text: str) -> str:
    match = re.search(
        r"(?:skills|highlights|technical skills)(.*?)(?:work history|experience|education|projects|certifications|$)",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return match.group(1)

    return text[:1200]


def _extract_role_terms(text: str) -> list[str]:
    role_terms = re.findall(
        r"\b[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,2}\s+(?:Manager|Accountant|Analyst|Specialist|Developer|Engineer|Advisor|Consultant|Coordinator|Technician|Officer|Representative)\b",
        text,
    )
    role_terms.extend(
        re.findall(
            r"\b(?:Investment Banking|Operations|Tax|Customer Relations|Business Development)\s+(?:Manager|Accountant|Analyst|Specialist|Developer|Engineer|Advisor|Consultant|Coordinator|Technician|Officer|Representative)\b",
            text,
            flags=re.IGNORECASE,
        )
    )
    return role_terms


def _extract_short_tool_terms(text: str) -> list[str]:
    return re.findall(r"\b(?:Java|Python|SQL|Excel|QuickBooks|PowerPoint|Tableau|Salesforce|CCH ATX|MS Office|Microsoft Office Suite)\b", text)


def _extract_repeated_phrases(text: str) -> list[str]:
    words = re.findall(r"\b[A-Za-z][A-Za-z+#.-]{2,}\b", text.lower())
    phrases = [" ".join(words[index : index + 2]) for index in range(len(words) - 1)]
    phrase_counts = Counter(phrases)

    return [
        phrase.title()
        for phrase, count in phrase_counts.most_common(20)
        if count > 1 and not _is_noise_phrase(phrase)
    ]


def _extract_certification_terms(terms: list[str]) -> list[str]:
    return [
        term
        for term in terms
        if any(word in term.lower() for word in ("certified", "certification", "certificate"))
    ][:5]


def _deduplicate_terms(terms: list[str], limit: int) -> list[str]:
    seen = set()
    clean_terms = []

    for term in terms:
        clean_term = _clean_term(term)
        lookup = clean_term.lower()

        if clean_term and lookup not in seen and not _is_noise_phrase(lookup):
            seen.add(lookup)
            clean_terms.append(clean_term)

        if len(clean_terms) >= limit:
            break

    return clean_terms


def _clean_term(term: str) -> str:
    term = re.sub(r"[^A-Za-z0-9+#./ -]", " ", str(term))
    term = re.sub(r"\s+", " ", term).strip(" -./")
    term = _remove_resume_heading_words(term)
    if not _looks_like_skill_term(term):
        return ""
    return term[:60]


def _is_noise_phrase(phrase: str) -> bool:
    noise_words = {
        "and",
        "the",
        "with",
        "for",
        "from",
        "this",
        "that",
        "resume",
        "experience in",
        "knowledge of",
        "skills and",
        "company name",
        "city state",
    }
    lowered = phrase.lower()
    return (
        lowered in noise_words
        or len(lowered) < 3
        or any(char.isdigit() for char in lowered)
    )


def _looks_like_skill_term(term: str) -> bool:
    lowered = term.lower().strip()
    words = lowered.split()

    if not words or len(words) > 4:
        return False

    blocked_fragments = (
        "company name",
        "city",
        "state",
        "may to",
        "to august",
        "advised on",
        "communicated with",
        "performed",
        "built",
        "read",
        "create",
        "improve",
        "facilitate",
        "screen for",
        "ranked",
        "potential targets",
        "flexible architecture",
        "premium scenarios",
        "summer analyst",
    )
    if any(fragment in lowered for fragment in blocked_fragments):
        return False

    if len(words) == 1 and len(words[0]) < 4:
        return False

    return True


def _remove_resume_heading_words(term: str) -> str:
    replacements = {
        "Professional Summary Skills": "",
        "Professional Summary": "",
        "Summary Skills": "",
        "Professional": "",
        "Summary": "",
        "Skills": "",
    }

    for old, new in replacements.items():
        term = term.replace(old, new).strip()

    return term


def _remove_markdown_fence(text: str) -> str:
    text = text.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)

    if match:
        return match.group(1).strip()

    return text


def _safe_exception_message(exc: Exception, api_key: str) -> str:
    message = f"{type(exc).__name__}: {exc}"

    if api_key:
        message = message.replace(api_key, "[REDACTED_API_KEY]")

    message = re.sub(r"AIza[0-9A-Za-z_-]{20,}", "[REDACTED_API_KEY]", message)
    return message


def _empty_skill_result() -> dict:
    return {key: [] for key in EXPECTED_KEYS}


def _is_valid_skill_result(skills: dict) -> bool:
    return isinstance(skills, dict) and all(key in skills for key in EXPECTED_KEYS)
