# 🚆 CBE-Aura — AI Railway Announcement Generator (Coimbatore Junction)

An AI-powered system designed specifically for **Coimbatore Junction (CBE)**. It fetches live train data and generates natural, professional announcements in **Tamil, English, and Hindi**, complete with high-quality MP3 audio.

---

## ✨ Key Features

- 🛰️ **Live Train Fetching** — Fetches real-time status (platform, delay, arrival time) directly from RapidAPI/NTES.
- 🤖 **AI-Generated Content** — Uses **Gemini 2.5 Flash** to create empathetic, status-aware announcements (On-time, Delayed, or Departing).
- 🔊 **Clear Audio Output** — Generates MP3 files for each language using Google Text-to-Speech (gTTS).
- 🕒 **Smart Time Handling** — Automatically converts 24-hour time (e.g., 18:09) into natural spoken words (e.g., "eighteen hours nine minutes").
- 🌐 **Multilingual Script Support** — Strictly translates proper nouns (Train names, Stations) into the target language script (Tamil/Hindi).
- 📋 **History Log** — Save and replay every announcement generated for record-keeping.

---

## 🛠️ Tech Stack

| Category        | Technology             | Description                                    |
|-----------------|------------------------|------------------------------------------------|
| **Backend**     | **Python / Flask**     | Lightweight web server                         |
| **AI (LLM)**    | **Gemini 2.5 Flash**   | Multilingual reasoning and prompt engineering. |
| **Live Data**   | **RapidAPI (NTES)**    | Real-time Indian Railway tracking & status.    |
| **Speech**      | **gTTS**               | High-quality text-to-speech conversion.        |
| **Frontend**    | **HTML5 / CSS3 / JS**  | Responsive dark-mode dashboard (Vanilla JS).   |
| **DevOps**      | **python-dotenv**      | Secure environment variable management.        |

---

## 🔌 How the APIs Work

The project's seamless experience is powered by the intelligent orchestration of three primary APIs:

### 📡 RapidAPI (NTES - Indian Railway Data)
- **Live Tracking**: When you enter a train number and click "Fetch Live," the system sends a request to RapidAPI. It adaptively maps the request based on the configured host (e.g., `indian-railway-irctc.p.rapidapi.com`).
- **Data Filtering**: The service receives a full list of stations in the train's route. It specifically filters this list to find **Coimbatore Junction (CBE)**.
- **Delay Intelligence**: By comparing the `arrivalTime` (scheduled) with the `actual_arrival_time` (expected), the system calculates the exact delay in minutes. This ensures the announcement always reflects the most current information.

### 🧠 Google Gemini API (GenAI)
- **Multilingual Reasoning**: Unlike simple translation, Gemini uses a single, carefully crafted prompt to generate announcements in Tamil, English, and Hindi simultaneously. This ensures the tone remains consistent across all languages.
- **Strict Formatting**: The prompt enforces a professional "Railway Voice" with specific rules:
    - **Spoken Time**: Converts `18:09` to "eighteen hours nine minutes" so the TTS output is clear and natural.
    - **Script Translation**: Automatically translates English train and station names into their respective scripts (Tamil/Hindi).
    - **Situational Tone**: Automatically adjusts the phrasing based on whether the train is on-time (welcoming) or delayed (empathetic apology).

### 🔊 gTTS (Google Text-to-Speech)
- **Audio Conversion**: Once Gemini returns the announcement text, the system sends each language's text to the gTTS service.
- **Localized Voice**: It uses regional language codes (`ta` for Tamil, `hi` for Hindi, `en` for English) to ensure the pronunciation and accent match the target language.
- **Instant Playback**: The resulting MP3 files are stored locally in the `outputs/audio/` folder and served directly to the browser for instant playback.

---

## 🔄 Project Workflow

The application follows a structured 5-step pipeline:

1.  **Input & Live Fetch**: The user enters a 5-digit Train Number. Clicking "Fetch Live" triggers an asynchronous request to the `ntes_service`.
2.  **Adaptive Parsing**: The system locates Coimbatore Junction (CBE) in the train's route, extracts the actual expected time, and calculates the arrival delay in minutes.
3.  **UI Population**: The dashboard form is automatically populated with the live train name, platform, delayed arrival time, and delay duration.
4.  **AI Orchestration**: Upon clicking "Generate", the `llm_service` builds a strict, situation-aware prompt for **Gemini**. It enforces a professional 24-hour spoken-word time format and localized script translation.
5.  **Multimodal Output**:
    - **Announcement Text**: Displayed in Tamil, English, and Hindi.
    - **MP3 Audio**: Generated for all three languages.
    - **History**: The full response is logged into `outputs/responses/` for future reference.

---

## 🏗️ Project Structure

```text
├── app.py                      # Flask web server & route handling
├── config.py                   # Centralized configuration (API, Paths, Langs)
├── services/
│   ├── llm_service.py          # Gemini AI prompt engineering & structural logic
│   ├── ntes_service.py         # Live train API bridge & adaptive parsing
│   ├── tts_service.py          # Audio generation (gTTS)
│   └── formatter.py            # LLM output cleanup & validation
├── templates/
│   ├── index.html              # Interactive dashboard with "Fetch Live" feature
│   ├── result.html             # Announcement player & visual display
│   └── history.html            # Historical record management
└── outputs/                    # Generated media and data persistence
```

---

## 🚀 Quick Setup

1. **Install Dependencies**: `pip install -r requirements.txt`
2. **Configure .env**: Add `GEMINI_API_KEY` and `RAPIDAPI_KEY` (Active subscription to Indian Railway).
3. **Run App**: `python app.py` (App runs on **[http://localhost:5001](http://localhost:5001)**).

Built with ❤️ for Indian Railways simulation and passenger service automation.
