import os
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_SEARCH_URL = "https://api.openwebninja.com/jsearch/search-v2"
DEFAULT_FALLBACK_SEARCH_URL = "https://api.openwebninja.com/jsearch/search"


def search_jobs(
    query: str, location: str = "", page: int = 1, num_pages: int = 1
) -> dict:
    load_dotenv(ENV_PATH)
    provider = os.getenv("JOB_API_PROVIDER", "openwebninja").lower()
    api_key = os.getenv("OPENWEBNINJA_API_KEY")
    search_url = os.getenv("OPENWEBNINJA_SEARCH_URL", DEFAULT_SEARCH_URL)
    fallback_search_url = os.getenv(
        "OPENWEBNINJA_FALLBACK_SEARCH_URL", DEFAULT_FALLBACK_SEARCH_URL
    )

    if provider != "openwebninja":
        return {
            "jobs": [],
            "error": "Unsupported JOB_API_PROVIDER. Use openwebninja for now.",
            "url": None,
            "params": {},
        }

    if not api_key:
        return {
            "jobs": [],
            "error": "OPENWEBNINJA_API_KEY is missing. Add it to backend/.env to enable job search.",
            "url": None,
            "params": {},
        }

    final_query = build_final_query(query, location)
    headers = {
        "x-api-key": api_key,
        "Accept": "application/json",
    }
    params = {"query": final_query}
    request_url = build_request_url(search_url, final_query)
    attempted_urls = [request_url]

    result = _make_request(request_url, headers, api_key)

    if result["status_code"] == 404 and fallback_search_url != search_url:
        fallback_request_url = build_request_url(fallback_search_url, final_query)
        attempted_urls.append(fallback_request_url)
        result = _make_request(fallback_request_url, headers, api_key)
        if not result["error"]:
            search_url = fallback_search_url

    if result["error"]:
        return {
            "jobs": [],
            "error": result["error"],
            "url": search_url,
            "params": params,
            "attempted_urls": attempted_urls,
        }

    jobs = [_normalize_job(job) for job in _extract_job_items(result["data"])[:5]]
    return {
        "jobs": jobs,
        "error": None,
        "url": search_url,
        "params": params,
        "attempted_urls": attempted_urls,
    }


def _make_request(request_url: str, headers: dict, api_key: str) -> dict:
    try:
        response = requests.get(request_url, headers=headers, timeout=45)
        if not response.ok:
            safe_response_text = _redact_api_key(response.text, api_key)
            return {
                "data": None,
                "status_code": response.status_code,
                "error": (
                    "OpenWeb Ninja JSearch API request failed: "
                    f"{response.status_code} - {safe_response_text}"
                ),
            }
        return {"data": response.json(), "status_code": response.status_code, "error": None}
    except Exception as exc:
        return {
            "data": None,
            "status_code": None,
            "error": f"OpenWeb Ninja JSearch API request failed: {_safe_error_message(exc, api_key)}",
        }


def _extract_job_items(data) -> list[dict]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]

    if not isinstance(data, dict):
        return []

    for key in ("data", "jobs", "results", "items"):
        items = data.get(key)
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]

    return []


def _normalize_job(job: dict) -> dict:
    return {
        "title": _first_value(job, "title", "job_title"),
        "company": _first_value(job, "company", "employer_name"),
        "location": _job_location(job),
        "description": _first_value(job, "description", "job_description"),
        "apply_link": _first_value(job, "apply_link", "job_apply_link", "url"),
        "source": _first_value(job, "source", "job_publisher"),
        "posted_at": _first_value(job, "posted_at", "job_posted_at_datetime_utc"),
    }


def _job_location(job: dict) -> str:
    direct_location = _first_value(job, "location", "job_location")
    if direct_location:
        return direct_location

    location_parts = [
        job.get("job_city", ""),
        job.get("job_state", ""),
        job.get("job_country", ""),
    ]
    return ", ".join(str(part).strip() for part in location_parts if part)


def _first_value(data: dict, *keys: str) -> str:
    for key in keys:
        value = data.get(key)
        if value:
            return str(value).strip()
    return ""


def build_final_query(query: str, location: str = "") -> str:
    clean_query = " ".join((query or "").split())
    clean_location = " ".join((location or "").split())

    if clean_location:
        return f"{clean_query} jobs in {clean_location}".strip()

    return f"{clean_query} jobs".strip()


def build_request_url(search_url: str, final_query: str) -> str:
    separator = "&" if "?" in search_url else "?"
    return f"{search_url}{separator}query={quote(final_query)}"


def _safe_error_message(exc: Exception, api_key: str) -> str:
    message = f"{type(exc).__name__}: {exc}"
    return _redact_api_key(message, api_key)


def _redact_api_key(message: str, api_key: str) -> str:
    if api_key:
        message = message.replace(api_key, "[REDACTED_API_KEY]")
    return message
