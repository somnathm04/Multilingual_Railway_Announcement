"""
services/formatter.py — JSON validation and cleaning for LLM responses
"""

import json
import re
from config import LANGUAGES


def clean_llm_output(raw: str) -> dict:
    """
    Strip markdown code fences and parse JSON from raw LLM text.
    Returns parsed dict or raises ValueError.
    """
    # Remove ```json ... ``` or ``` ... ``` wrappers
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())

    # Extract first JSON object found (handles leading/trailing text)
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in LLM response.")

    try:
        return json.loads(match.group())
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON parse error: {e}\nRaw snippet: {cleaned[:300]}")


def validate_response(data: dict) -> tuple[bool, str]:
    """
    Validate that the parsed response has the required structure.
    Returns (is_valid, error_message).
    """
    if "announcements" not in data:
        return False, "Missing 'announcements' key."

    announcements = data["announcements"]
    missing = [lang for lang in LANGUAGES if lang not in announcements]
    if missing:
        return False, f"Missing language keys: {missing}"

    empty = [lang for lang in LANGUAGES if not announcements.get(lang, "").strip()]
    if empty:
        return False, f"Empty announcement for: {empty}"

    return True, ""


def format_display(data: dict) -> dict:
    """
    Prepare response data for template rendering.
    Adds display metadata alongside announcement text.
    """
    from config import LANGUAGE_DISPLAY, LANGUAGE_FLAGS

    announcements = data.get("announcements", {})
    display = {}

    for lang in LANGUAGES:
        display[lang] = {
            "text":  announcements.get(lang, ""),
            "label": LANGUAGE_DISPLAY.get(lang, lang.title()),
            "flag":  LANGUAGE_FLAGS.get(lang, "🌐"),
        }

    return display
