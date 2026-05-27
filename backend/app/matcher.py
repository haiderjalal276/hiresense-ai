import re

from app.skill_extractor import EXPECTED_KEYS


MISSING_SKILL_TRIGGERS = (
    "required",
    "requirements",
    "qualifications",
    "experience with",
    "knowledge of",
    "proficient in",
    "familiar with",
    "must have",
    "preferred",
)


def flatten_skills(skills: dict) -> list[str]:
    seen = set()
    flattened = []

    if not isinstance(skills, dict):
        return flattened

    for key in EXPECTED_KEYS:
        values = skills.get(key, [])
        if not isinstance(values, list):
            continue

        for value in values:
            display_value = str(value).strip()
            lookup_value = display_value.lower()

            if display_value and lookup_value not in seen:
                seen.add(lookup_value)
                flattened.append(display_value)

    return flattened


def calculate_job_match(
    candidate_skills: dict,
    job_description: str,
    predicted_category: str = "",
    job_title: str = "",
) -> dict:
    candidate_list = flatten_skills(candidate_skills)
    job_text = f"{job_title} {job_description}".lower()
    matched_skills = [
        skill for skill in candidate_list if _skill_matches_text(skill, job_text)
    ]

    if candidate_list:
        skill_overlap_score = round((len(matched_skills) / len(candidate_list)) * 100, 2)
    else:
        skill_overlap_score = 0

    category_score = _calculate_category_score(predicted_category, job_text)
    semantic_score = _calculate_semantic_score()
    match_percentage = round(
        (0.7 * skill_overlap_score)
        + (0.2 * category_score)
        + (0.1 * semantic_score),
        2,
    )

    return {
        "match_percentage": match_percentage,
        "matched_skills": matched_skills,
        "possible_missing_skills": _extract_possible_missing_skills(
            job_description, matched_skills
        ),
        "skill_overlap_score": skill_overlap_score,
        "category_score": category_score,
        "semantic_score": semantic_score,
    }


def _skill_matches_text(skill: str, job_text: str) -> bool:
    skill_text = skill.lower().strip()
    if not skill_text:
        return False

    if skill_text in job_text:
        return True

    important_words = [
        word
        for word in re.findall(r"[a-z0-9+#.]+", skill_text)
        if len(word) > 2
    ]
    if not important_words:
        return False

    matches = sum(1 for word in important_words if word in job_text)
    return matches >= max(1, len(important_words) - 1)


def _calculate_category_score(predicted_category: str, job_text: str) -> int:
    category_words = [
        word
        for word in re.split(r"[-\s]+", predicted_category.lower())
        if len(word) > 2
    ]

    if any(word in job_text for word in category_words):
        return 100

    return 0


def _calculate_semantic_score() -> int:
    try:
        import sentence_transformers  # noqa: F401
    except Exception:
        return 0

    return 0


def _extract_possible_missing_skills(
    job_description: str, matched_skills: list[str]
) -> list[str]:
    matched_lookup = {skill.lower() for skill in matched_skills}
    missing_phrases = []
    seen = set()

    for sentence in re.split(r"(?<=[.!?])\s+|\n+", job_description or ""):
        lowered = sentence.lower()
        if not any(trigger in lowered for trigger in MISSING_SKILL_TRIGGERS):
            continue

        phrase = _short_phrase(sentence)
        lookup = phrase.lower()

        if phrase and lookup not in seen and not _already_matched(lookup, matched_lookup):
            seen.add(lookup)
            missing_phrases.append(phrase)

        if len(missing_phrases) >= 10:
            break

    return missing_phrases


def _short_phrase(sentence: str) -> str:
    phrase = re.sub(r"\s+", " ", sentence).strip(" -:;,.")
    words = phrase.split()
    return " ".join(words[:12])


def _already_matched(phrase: str, matched_lookup: set[str]) -> bool:
    return any(skill in phrase for skill in matched_lookup)
