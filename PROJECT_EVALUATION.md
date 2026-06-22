# Project Evaluation — AI-Powered Railway Announcement Generator
**Coimbatore Junction (CBE) | Southern Railway | Indian Railways**

---

## Evaluation

| Criterion | Marks |
|---|---|
| System Design & Architecture | 5 |
| Implementation & Functionality | 10 |
| Procedural Workflow with Workflow Diagram | 5 |
| Use of LLM Techniques | 10 |
| Performance & Evaluation | 10 |
| **Total** | **40** |

---

## 1. System Design & Architecture — (5 Marks)

### Overview
The system follows a **modular, service-oriented architecture** built on a Python Flask backend with a responsive HTML/CSS/JavaScript frontend. Each concern (data fetching, language generation, text-to-speech, formatting) is cleanly separated into independent service modules, enabling maintainability and extensibility.

### Key Architectural Components

```
LLM_Train_Announcement_live/
│
├── app.py                        # Flask application entry point & route definitions
├── config.py                     # Centralized environment variable management
│
├── services/
│   ├── ntes_service.py           # Live train data fetching (RapidAPI / IRCTC)
│   ├── llm_service.py            # Gemini LLM prompt engineering & response parsing
│   ├── tts_service.py            # Text-to-speech audio generation (gTTS + pydub)
│   └── formatter.py              # Display formatting utilities
│
├── prompts/
│   └── announcement_prompt.txt   # Reusable, versioned multilingual prompt template
│
├── templates/
│   ├── index.html                # Main UI — Live Board + Announcement Form
│   ├── result.html               # Generated announcement result viewer
│   └── history.html              # Past announcements history browser
│
├── static/
│   ├── style.css                 # Premium UI styling & animations
│   ├── chime.mp3                 # Railway announcement chime audio
│   └── logo.png                  # Station branding
│
├── outputs/
│   └── audio/                    # Timestamped generated audio files (MP3)
│
└── .env                          # API keys and environment configuration
```

### Design Principles Applied
- **Separation of Concerns**: Data fetching, AI generation, audio synthesis, and presentation are fully decoupled.
- **Adaptive API Layer**: The `ntes_service` uses a `config_map` pattern to support multiple RapidAPI providers without changing application logic.
- **Graceful Degradation**: If live data is unavailable, the system falls back to manual form entry while keeping the UI functional.
- **Timestamped Persistence**: Audio and metadata outputs are uniquely timestamped (`[timestamp]_[train_no]_[lang].mp3`) to prevent overwrites and preserve history.

---

## 2. Implementation & Functionality — (10 Marks)

### Core Features Implemented

#### 2.1 CBE Live Station Board
- Fetches real-time train arrivals/departures at Coimbatore Junction for a **2-hour window** using the `/liveStation` endpoint of `irctc-api2.p.rapidapi.com`.
- Displays Train Number, Name, Platform, Expected Arrival, Expected Departure, and On-Time/Late status.
- **One-Click Population**: Users click "Use" on any live train to instantly fill the announcement form.
- Auto-loads on page open; manually refreshable via the Refresh Board button.

#### 2.2 Individual Train Live Fetch
- Users can enter any 5-digit Indian Railways train number and click **Fetch**.
- The system calls the `/liveTrain` endpoint, extracts live position and delay data, and **calculates Coimbatore-specific arrival/departure times** using:
  ```
  CBE ETA = current_time + next_stoppage_time_diff
  CBE ETD = CBE ETA + 3 minutes (standard station stop)
  ```
- Delay is sourced from `next_stoppage_delay` (the expected delay AT CBE, not the current station).
- Both scheduled and delayed forms are correctly handled.

#### 2.3 Multilingual Announcement Generation
- Generates announcements in **Tamil, English, and Hindi** simultaneously via Google Gemini AI.
- Enforces strict station-standard structures:
  - **Tamil**: *"பயணிகளின் கனிவான கவனத்திற்கு"* → Train Info → Platform → Time → Closing
  - **Hindi**: *"यात्रियों कृपया ध्यानार्थ"* → Train Info → Platform → Time → Closing
  - **English**: Standard professional station announcement format
- Handles **3 announcement types**: On-Time Arrival, Delayed Arrival, and Departure.
- Abbreviations like "Jn" are automatically expanded to "junction" for correct TTS pronunciation.

#### 2.4 Text-to-Speech Audio Generation
- Converts each language's announcement to speech using **gTTS** (Google Text-to-Speech).
- Automatically prepends a professional **"Ding-Dong" railway chime** (`chime.mp3`) with a 500ms silent buffer to Tamil announcements using `pydub`.
- Generates 3 separate MP3 files per session (one per language) with unique timestamped filenames.

#### 2.5 History & Playback
- Every generated announcement is saved with its metadata (train details, text, audio paths) to `outputs/`.
- The `/history` page lets users browse all past announcements and replay any audio directly.
- Delete functionality with auto-hiding flash notifications.

---

## 3. Procedural Workflow with Workflow Diagram — (5 Marks)

### End-to-End Workflow

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER OPENS HOMEPAGE                          │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│              CBE LIVE BOARD auto-loads (JS → /api/station-live)     │
│         ntes_service → irctc-api2 /liveStation → Returns 3 trains  │
│              Board renders: Train No | Name | PF | ETA | Status    │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ User clicks "Use" OR enters train no.
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     TRAIN DETAILS FORM POPULATED                    │
│    (Auto-fill from board) OR (Manual Fetch → /api/fetch-train/xxxx)│
│    Fields: Train No, Name, Origin, Destination, Platform, Time,     │
│            Status (on_time / delayed / departure), Delay Duration   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ User clicks "Generate Announcement"
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   POST /generate (Flask Route)                      │
│   1. llm_service: Build prompt → Call Gemini API → Parse JSON       │
│      Returns: { tamil: "...", english: "...", hindi: "..." }        │
│   2. tts_service: For each language →                               │
│      Tamil:   Chime MP3 + gTTS Audio → Merged via pydub → Save     │
│      English: gTTS Audio → Save                                     │
│      Hindi:   gTTS Audio → Save                                     │
│   3. save_json(): Persist metadata + audio paths with timestamp     │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   RESULT PAGE (/generate)                           │
│   Shows: Announcement text in Tamil / English / Hindi               │
│   Audio: Inline player for each language                            │
│   Actions: Play Audio | Back to Home | View History                 │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ User navigates to History
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   HISTORY PAGE (/history)                           │
│   Lists all past announcements (timestamped)                        │
│   View: Re-read text, replay audio                                  │
│   Delete: Remove record with flash notification                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 4. Use of LLM Techniques — (10 Marks)

### 4.1 Model Used
**Google Gemini** (via the `google-genai` Python SDK) is used for multilingual natural language generation.

The model receives a structured JSON prompt and must return a strict JSON response, ensuring parseable, consistent output.

### 4.2 Prompt Engineering Techniques

#### Structured System Prompting
The prompt in `prompts/announcement_prompt.txt` enforces:
- **Role assignment**: "You are a professional Indian railway station announcer."
- **Output schema**: The model is forced to return only valid JSON in a predefined structure.
- **Negative constraints**: Explicit "DO NOT" instructions prevent common errors (e.g., "Do NOT translate station codes", "Do NOT add delay again to the revised time").

#### Few-Shot Structural Templates
Each announcement type (Delayed / On-Time / Departure) has its own **exact numbered structure** baked into the prompt:

```
TAMIL STRUCTURE:
1. 'பயணிகளின் கனிவான கவனத்திற்கு,'
2. 'ரயில் எண் [spelled train number], ...'
3. 'பிளாட்பார்ம் எண் {platform} இல் [time] வந்து சேரும்.'
4. 'இந்திய ரயில்வேயில் பயணிக்கும் உங்களுக்கு நன்றி.'
```

This is equivalent to **few-shot prompting in structure**, guiding the model toward exactly the desired format without providing exhaustive examples.

#### Dynamic Context Injection
The Python code dynamically builds the prompt string at runtime, injecting:
- Train number (spelled digit-by-digit for spoken format)
- Station names, platform, via stations
- Computed arrival/departure times
- Delay context and apology instructions

#### Status-Aware Prompt Branching
`llm_service.py` builds entirely different `status_instruction` blocks for each of the 3 announcement types, ensuring:
- Delayed trains always include an **empathetic apology**.
- Departure announcements use warm journey-wish closings.
- On-time announcements state the exact 24-hour spoken-word arrival time.

#### Output Normalization (Post-Processing)
After the LLM response is parsed:
- **Abbreviation expansion**: "Jn" → "junction" in English text before TTS synthesis
- **JSON extraction**: A regex fallback extracts the JSON block even if the model wraps it in markdown code fences

### 4.3 Multilingual Capability
The model simultaneously generates grammatically correct announcements in:
- **Tamil** (a morphologically complex Dravidian language)
- **English** (standard station format)
- **Hindi** (Devanagari script, formal register)

Proper nouns (train names, station names) are translated/transliterated into each target script automatically by the LLM.

---

## 5. Performance & Evaluation — (10 Marks)

### 5.1 API Reliability
| Component | Provider | Reliability Notes |
|---|---|---|
| Live Station Board | `irctc-api2.p.rapidapi.com` | Verified: returns 3 trains for 2h CBE window |
| Live Train Fetch | `irctc-api2.p.rapidapi.com` | Flat JSON response; CBE ETA computed from `next_stoppage_time_diff` |
| LLM Generation | Google Gemini API | JSON output enforced; fallback handles markdown-wrapped responses |
| TTS Synthesis | gTTS (Google TTS) | Supports Tamil, English, Hindi; pydub merges chime for realism |

### 5.2 Accuracy of Timing
The ETA computation for CBE was validated against the live train 16378 (ERS-SBC Express):
- `next_stoppage_time_diff: "in 29 mins"` at 12:18 → computed CBE ETA: **12:47** ✅
- `next_stoppage_delay: 0` → Train expected on time at CBE despite 4-minute running delay ✅

### 5.3 Audio Quality
- Tamil announcements include a **Ding-Dong railway chime** prepended with a 500ms silence for realism.
- gTTS produces natural-sounding speech for all three languages.
- Files are uniquely timestamped, preventing overwrites and ensuring independent playback from history.

### 5.4 UI/UX Performance
- The Live Board auto-loads on page open; each fetch completes within ~2 seconds.
- Form state is intelligently managed: delay/arrival fields show/hide based on announcement type.
- Flash notifications auto-dismiss after 3 seconds using CSS transitions.

### 5.5 Error Handling
| Scenario | System Response |
|---|---|
| API quota exceeded (429) | Clear terminal log: "RapidAPI Quota Exceeded" |
| Train not running (success: false) | Returns empty; UI shows "Notice: Train Not Running At the Moment" |
| LLM returns markdown-wrapped JSON | Regex fallback extracts JSON block |
| `etd` missing or same as `eta` | Departure computed as `eta + max(delay, 3)` minutes |
| Next stoppage is not CBE | Data still returned with a terminal notice for manual review |

### 5.6 Scalability & Extensibility
- Adding a new RapidAPI provider requires only one new entry in the `config_map` dictionary in `ntes_service.py`.
- New languages can be added by updating `config.py` and the LLM prompt template.
- The timestamped history system scales naturally without a database — each record is a self-contained JSON + MP3 pair.

---

*Project developed for Coimbatore Junction (CBE), Southern Railway, Indian Railways.*
*Stack: Python · Flask · Google Gemini · gTTS · pydub · RapidAPI (irctc-api2)*
