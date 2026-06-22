"""
config.py — Centralized configuration for the Railway Announcement Generator.
This file manages API keys, model settings, regional languages, and path definitions.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
_BASE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_BASE, ".env"))

# ── API CONFIGURATION ────────────────────────────────────────────────────────

# Google Gemini API for announcement generation
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = "gemini-2.5-flash"

# Groq API for fallback announcement generation
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = "llama-3.3-70b-versatile"

# RapidAPI for NTES Live Train Status
RAPIDAPI_KEY: str  = os.getenv("RAPIDAPI_KEY", "")
RAPIDAPI_HOST: str = os.getenv("RAPIDAPI_HOST", "indian-railway1.p.rapidapi.com")

# ── STATION CONFIGURATION ─────────────────────────────────────────────────────

# Default station for local announcements (Coimbatore Junction)
DEFAULT_STATION_CODE: str = "CBE"
DEFAULT_STATION_NAME: str = "Coimbatore Junction"

# ── LANGUAGE CONFIGURATION ────────────────────────────────────────────────────

# Coimbatore Junction supports announcements in Tamil, English, and Hindi.
LANGUAGES: list[str] = [
    "tamil",
    "english",
    "hindi",
]

# gTTS (Google Text-to-Speech) language codes
GTTS_LANG_CODES: dict[str, str] = {
    "tamil":   "ta",
    "english": "en",
    "hindi":   "hi",
}

# Display names for the UI
LANGUAGE_DISPLAY: dict[str, str] = {
    "tamil":   "தமிழ் (Tamil)",
    "english": "English",
    "hindi":   "हिन्दी (Hindi)",
}

# Regional flag emojis for UI
LANGUAGE_FLAGS: dict[str, str] = {
    "tamil":   "🇮🇳",
    "english": "🇬🇧",
    "hindi":   "🇮🇳",
}

# ── PATH CONFIGURATION ────────────────────────────────────────────────────────

BASE_DIR             = os.path.dirname(os.path.abspath(__file__))

# Prompt template for Gemini
PROMPT_PATH          = os.path.join(BASE_DIR, "prompts", "announcement_prompt.txt")

# JSON list of sample trains for the UI
INPUT_PATH           = os.path.join(BASE_DIR, "input",   "sample_trains.json")

# Directory where generated MP3 files are stored
AUDIO_OUTPUT_DIR     = os.path.join(BASE_DIR, "outputs", "audio")

# Directory where generated JSON responses and histories are stored
RESPONSE_OUTPUT_DIR  = os.path.join(BASE_DIR, "outputs", "responses")
