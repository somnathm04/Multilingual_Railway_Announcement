"""
services/tts_service.py — Text-to-Speech using gTTS
"""

import os
from gtts import gTTS
from pydub import AudioSegment
from config import GTTS_LANG_CODES, AUDIO_OUTPUT_DIR, LANGUAGES, BASE_DIR
from utils.helpers import ensure_dir


def generate_audio(train_number: str, announcements: dict, ts: str = None) -> dict[str, str]:
    """
    Convert announcement text to MP3 audio for each language.

    Args:
        train_number: Train number used in filename (e.g. "12627")
        announcements: dict mapping language -> announcement text
        ts: Optional timestamp to ensure unique filenames in history
    
    Returns:
        dict mapping language -> relative audio file path (for Flask routes)
    """
    ensure_dir(AUDIO_OUTPUT_DIR)
    audio_paths: dict[str, str] = {}
    
    # Use timestamp if provided, otherwise fallback to empty string
    ts_prefix = f"{ts}_" if ts else ""

    for lang in LANGUAGES:
        text = announcements.get(lang, "")
        if not text.strip():
            print(f"[tts_service] Skipping {lang} — empty text.")
            continue

        # 0. Text Normalization for English (e.g., "Jn" -> "junction")
        if lang == "english":
            import re
            # Expand common railway abbreviations
            text = re.sub(r"\bJn\.?\b", "junction", text, flags=re.IGNORECASE)
            print(f"[tts_service] Normalized English text: {text[:50]}...")

        lang_code = GTTS_LANG_CODES.get(lang, "en")
        filename  = f"{ts_prefix}{train_number}_{lang}.mp3"
        filepath  = os.path.join(AUDIO_OUTPUT_DIR, filename)

        try:
            # 1. Generate speech using gTTS
            tts = gTTS(text=text, lang=lang_code, slow=False)
            tts.save(filepath)

            # 2. Prepend Chime for Tamil Announcements
            if lang == "tamil":
                chime_path = os.path.join(BASE_DIR, "static", "chime.mp3")
                if os.path.exists(chime_path):
                    chime = AudioSegment.from_mp3(chime_path)
                    speech = AudioSegment.from_mp3(filepath)
                    
                    # Merge: Chime + 500ms Silence + Speech
                    silence = AudioSegment.silent(duration=500)
                    combined = chime + silence + speech
                    
                    combined.export(filepath, format="mp3")
                    print(f"[tts_service] Added chime to {filename}")

            # Store relative path for the /audio/<filename> Flask route
            audio_paths[lang] = filename
            print(f"[tts_service] Saved {filename}")
        except Exception as e:
            print(f"[tts_service] Failed to generate audio for {lang}: {e}")
            audio_paths[lang] = ""

    return audio_paths
