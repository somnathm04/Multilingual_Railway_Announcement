"""
app.py — Main entry point for the Railway Announcement Generator (Flask).
This application provides routes to:
1. Generate multilingual announcements via AI.
2. Fetch live train status via RapidAPI.
3. Serve audio and historical records.
"""

import os
import json
from flask import (
    Flask, render_template, request, redirect,
    url_for, send_from_directory, flash, jsonify
)

# Configuration and Service imports
from config import (
    INPUT_PATH, AUDIO_OUTPUT_DIR, RESPONSE_OUTPUT_DIR, LANGUAGES,
    LANGUAGE_DISPLAY, LANGUAGE_FLAGS, GEMINI_API_KEY
)
from services.llm_service import generate_announcements
from services.tts_service import generate_audio
from services.ntes_service import fetch_live_status
from services.formatter import format_display
from utils.helpers import load_json, save_json, ensure_dir, timestamp

# ── INITIALIZATION ────────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Ensure required directories exist on startup
ensure_dir(AUDIO_OUTPUT_DIR)
ensure_dir(RESPONSE_OUTPUT_DIR)

# API Validation
if GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
    print(f"[startup] GEMINI_API_KEY loaded successfully.")
else:
    print("[startup] WARNING: GEMINI_API_KEY is missing or invalid in .env.")


# ── PAGE ROUTES ───────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Renders the main dashboard for manual entry or sample loading."""
    sample_trains = load_json(INPUT_PATH) if os.path.exists(INPUT_PATH) else []
    return render_template("index.html", sample_trains=sample_trains)


@app.route("/generate", methods=["POST"])
def generate():
    """
    Primary endpoint to generate multilingual announcements and audio.
    1. Orchestrates the Gemini prompt generation.
    2. Converts generated text to speech (gTTS).
    3. Persists the result for the history log.
    """
    train_data = {
        "train_name":     request.form.get("train_name",     "").strip(),
        "train_no":       request.form.get("train_no",       "").strip(),
        "origin":         request.form.get("origin",         "").strip(),
        "destination":    request.form.get("destination",    "").strip(),
        "via":            request.form.get("via",            "").strip(),
        "platform":       request.form.get("platform",       "").strip(),
        "arrival_time":   request.form.get("arrival_time",   "").strip(),
        "departure_time": request.form.get("departure_time", "").strip(),
        "status":         request.form.get("status",         "on_time").strip(),
        "delay_duration": request.form.get("delay_duration", "").strip(),
    }

    # Validation
    if not train_data["train_name"] or not train_data["train_no"]:
        flash("Train Name and Train Number are required.", "error")
        return redirect(url_for("index"))

    try:
        # 1. AI Generation (Multilingual Prompting)
        result = generate_announcements(train_data)

        # 2. Text-to-Speech Generation
        ts = timestamp()
        audio_paths = generate_audio(
            train_number=train_data["train_no"],
            announcements=result["announcements"],
            ts=ts
        )

        # 3. History Persistence
        response_file = os.path.join(
            RESPONSE_OUTPUT_DIR,
            f"{ts}_{train_data['train_no']}.json"
        )
        result.update({
            "audio_files": audio_paths,
            "generated_at": ts,
            "input": train_data
        })
        save_json(result, response_file)

        # 4. Display Logic
        # Ensure arrival_time and departure_time are present in train for summary display
        if not train_data.get("arrival_time") and result.get("arrival_time"):
            train_data["arrival_time"] = result["arrival_time"]
        if not train_data.get("departure_time") and result.get("departure_time"):
            train_data["departure_time"] = result["departure_time"]

        display = format_display(result)

        return render_template(
            "result.html",
            train=train_data,
            result=result,
            display=display,
            audio_paths=audio_paths,
            languages=LANGUAGES,
        )

    except Exception as e:
        flash(f"Oops! Something went wrong: {e}", "error")
        return redirect(url_for("index"))


@app.route("/history")
def history():
    """Displays the last 20 generated announcements from the local database."""
    files = sorted(
        [f for f in os.listdir(RESPONSE_OUTPUT_DIR) if f.endswith(".json")],
        reverse=True,
    )
    records = []
    for fname in files[:20]:
        data = load_json(os.path.join(RESPONSE_OUTPUT_DIR, fname))
        if data:
            records.append({
                "filename":     fname,
                "train_name":   data.get("train_name", "Unknown"),
                "train_number": data.get("train_number", "—"),
                "generated_at": data.get("generated_at", "—"),
                "input":        data.get("input", {}),
            })
    return render_template("history.html", records=records)


@app.route("/history/<filename>")
def view_history(filename: str):
    """Deep-link to view a specific historical announcement."""
    filepath = os.path.join(RESPONSE_OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        flash("Record not found.", "error")
        return redirect(url_for("history"))

    result = load_json(filepath)
    display = format_display(result)
    train = result.get("input", {})
    # Ensure arrival_time and departure_time are present in train for summary display
    if not train.get("arrival_time") and result.get("arrival_time"):
        train["arrival_time"] = result["arrival_time"]
    if not train.get("departure_time") and result.get("departure_time"):
        train["departure_time"] = result["departure_time"]
    audio_paths = result.get("audio_files", {})

    return render_template(
        "result.html",
        train=train,
        result=result,
        display=display,
        audio_paths=audio_paths,
        languages=LANGUAGES,
        from_history=True,
    )


@app.route("/history/delete/<filename>", methods=["POST"])
def delete_history(filename: str):
    """Deletes a historical record and its associated audio files."""
    filepath = os.path.join(RESPONSE_OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        flash("Record not found.", "error")
        return redirect(url_for("history"))

    try:
        # Load data to find associated audio files
        data = load_json(filepath)
        audio_files = data.get("audio_files", {})
        
        # 1. Delete associated audio files
        for lang, audio_name in audio_files.items():
            audio_path = os.path.join(AUDIO_OUTPUT_DIR, audio_name)
            if os.path.exists(audio_path):
                os.remove(audio_path)
        
        # 2. Delete the JSON record
        os.remove(filepath)
        
        flash("Record deleted successfully.", "success")
    except Exception as e:
        flash(f"Failed to delete record: {e}", "error")

    return redirect(url_for("history"))


# ── UTILITY / API ROUTES ──────────────────────────────────────────────────────

@app.route("/audio/<filename>")
def serve_audio(filename: str):
    """API endpoint to serve generated MP3 files."""
    return send_from_directory(AUDIO_OUTPUT_DIR, filename)


@app.route("/api/fetch-train/<train_no>")
def api_fetch_train(train_no: str):
    """
    API endpoint for Live Train Status (AJAX).
    Connects to the RapidAPI service to fetch real-time location and delay data.
    """
    data = fetch_live_status(train_no)
    
    if not data:
        return jsonify({"success": False, "message": "Failed to fetch train data."}), 404
    
    return jsonify({"success": True, "data": data})


# ── MAIN ENTRY POINT ─────────────────────────────────────────────────────────



if __name__ == "__main__":
    # Note: Running on port 5001 to avoid potential conflicts on localhost
    app.run(debug=True, host="127.0.0.1", port=5001)
