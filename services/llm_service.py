"""
services/llm_service.py — AI-powered railway announcement generation using Gemini.
This service builds dynamic prompts based on train status (on-time, delayed, departing)
and handles multilingual output (Tamil, English, Hindi) with strict formatting rules.
"""

from google import genai
from groq import Groq
from config import (
    GEMINI_API_KEY, GEMINI_MODEL,
    GROQ_API_KEY, GROQ_MODEL,
    PROMPT_PATH
)
from services.formatter import clean_llm_output, validate_response

def _spell_train_number(train_no: str) -> str:
    """
    Read digit-by-digit for clear audio: '12625' → '1 2 6 2 5'.
    If the word 'Ctl' (case-insensitive) is present, spell it as 'Central'.
    """
    # Replace 'Ctl' (case-insensitive, as a word) with 'Central'
    import re
    s = train_no
    s = re.sub(r'\bCtl\b', 'Central', s, flags=re.IGNORECASE)
    # Now spell out digits only, leave other words as is
    parts = []
    for token in s.split():
        if token.isdigit():
            parts.append(" ".join(c for c in token))
        else:
            parts.append(token)
    return " ".join(parts)

def _build_status_context(train_data: dict) -> dict:
    """
    Build situation-specific instructions for the LLM.
    Explains the context (e.g. delay duration) and enforces strict 24h spoken-word time format.
    """
    status = train_data.get("status", "on_time").strip().lower()
    delay_duration = train_data.get("delay_duration", "").strip()
    platform = train_data.get("platform", "")
    departure_time = train_data.get("departure_time", "")
    arrival_time = train_data.get("arrival_time", "")

    # 1. DELAYED STATUS — Enforces empathetic tone and strict recalculated arrival time
    if status == "delayed":
        status_label = "DELAYED"
        delay_line   = f"- Delay Duration : {delay_duration}"
        status_instruction = (
            f"The train is running {delay_duration} late. "
            f"CRITICAL: The Arrival Time provided below ({arrival_time}) IS THE REVISED EXPECTED ARRIVAL TIME. Do NOT add delay again. "
            "CRITICAL: Translate all proper nouns (Train Name, Origin, Destination, Via stations) into the target language script (Tamil/Hindi). Do NOT leave them in English.\n\n"
            "In ALL THREE languages, sincerely apologize for the inconvenience. "
            "Use a polite and empathetic tone. Use the FOLLOWING EXACT STRUCTURE for Tamil and Hindi:\n\n"
            "TAMIL STRUCTURE:\n"
            "1. 'பயணிகளின் கனிவான கவனத்திற்கு,'\n"
            "2. 'ரயில் எண் [spelled train number], [translated train name], [translated origin]லிருந்து [translated via] வழியாக [translated destination] செல்லும் ரயில், [delay_duration] தாமதமாக வந்து கொண்டிருக்கிறது.'\n"
            f"3. 'இது {platform}வது நடைமேடைக்கு [Spoken-word-time] வந்து சேரும் என எதிர்பார்க்கப்படுகிறது.'\n"
            "4. 'இதனால் ஏற்படும் சிரமங்களுக்கு மிகவும் வருந்துகிறோம்.'\n"
            "5. 'இந்திய ரயில்வேயில் பயணிக்கும் உங்களுக்கு நன்றி.'\n\n"
            "HINDI STRUCTURE:\n"
            "1. 'यात्रियों कृपया ध्यानार्थ,'\n"
            "2. 'गाड़ी संख्या [spelled train number], [translated train name], [translated origin] से [translated via] के रास्ते [translated destination] जाने वाली रेल, [delay_duration] देरी से चल रही है।'\n"
            f"3. 'यह प्लेटफार्म नंबर {platform} पर [Spoken-word-time] आने की संभावना है।'\n"
            "4. 'यात्रियों को हुई असुविधा के लिए हमें गहरा खेद है।'\n"
            "5. 'भारतीय रेलवे में यात्रा करने के लिए धन्यवाद।'\n\n"
            "Express the time (e.g., 18:09) as follows consistently in all three languages:\n"
            "  • Tamil  : 'பதினெட்டு மணி ஒன்பது நிமிடங்களுக்கு'\n"
            "  • English: 'eighteen hours nine minutes'\n"
            "  • Hindi  : 'अठारह बजकर नौ मिनट'"
        )

    # 2. DEPARTURE STATUS — Enforces warm journey wishes
    elif status == "departure":
        status_label = "DEPARTING"
        delay_line   = ""
        status_instruction = (
            f"This is a DEPARTURE announcement. The train is departing from Platform {platform} "
            f"at {departure_time}. "
            "CRITICAL: Translate all proper nouns (Train Name, Origin, Destination, Via stations) into the target language script (Tamil/Hindi). Do NOT leave them in English.\n\n"
            "Use the FOLLOWING EXACT STRUCTURE for Tamil and Hindi:\n\n"
            "TAMIL STRUCTURE:\n"
            "1. 'பயணிகளின் கனிவான கவனத்திற்கு,'\n"
            "2. 'ரயில் எண் [spelled train number], [translated train name], [translated origin]லிருந்து [translated via] வழியாக [translated destination] வரை செல்லும் ரயில்,'\n"
            f"3. '{platform}வது நடைமேடையில் இருந்து [Spoken-word-time] புறப்படும்.'\n"
            "4. 'இந்திய ரயில்வேயில் பயணிக்கும் உங்களுக்கு நன்றி.'\n\n"
            "HINDI STRUCTURE:\n"
            "1. 'यात्रियों कृपया ध्यानार्थ,'\n"
            "2. 'गाड़ी संख्या [spelled train number], [translated train name], [translated origin] से [translated via] के रास्ते [translated destination] तक जाने वाली रेल,'\n"
            f"3. 'प्लेटफार्म नंबर {platform} से [Spoken-word-time] रवाना होगी।'\n"
            "4. 'भारतीय रेलवे में यात्रा करने के लिए धन्यवाद।'\n\n"
            "Express the departure time (e.g., 22:50) as follows:\n"
            "  • Tamil  : 'இருபத்தி இரண்டு மணி ஐம்பது நிமிடங்களுக்கு'\n"
            "  • English: 'twenty-two hours fifty minutes'\n"
            "  • Hindi  : 'बाईस बजकर पचास मिनट'"
        )

    # 3. ORIGINATING STATUS — Enforces originating announcement structure
    elif status == "originating":
        status_label = "ORIGINATING"
        delay_line   = ""
        status_instruction = (
            "For the kind attention of passengers, train number [spelled train number], [Train Name], from Coimbatore Junction to [Destination] via [Via stations], will depart from Platform [platform] at [Spoken-word-time]. We wish you a comfortable and safe journey.\n\n"
            "CRITICAL: Translate all proper nouns (Train Name, Origin, Destination, Via stations) into the target language script (Tamil/Hindi). Do NOT leave them in English.\n\n"
            "Use the FOLLOWING EXACT STRUCTURE for Tamil and Hindi (translate the above English announcement accordingly):\n\n"
            "TAMIL STRUCTURE:\n"
            "1. 'பயணிகளின் கனிவான கவனத்திற்கு,'\n"
            "2. 'ரயில் எண் [spelled train number], [translated train name], கோயம்புத்தூர் சந்திப்பிலிருந்து [translated via] வழியாக [translated destination] செல்லும் ரயில், [platform]வது நடைமேடையில் இருந்து [Spoken-word-time] புறப்படும்.'\n"
            "3. 'உங்களுக்கு ஒரு வசதியான மற்றும் பாதுகாப்பான பயணத்தை வாழ்த்துகிறோம்.'\n\n"
            "HINDI STRUCTURE:\n"
            "1. 'यात्रियों कृपया ध्यानार्थ,'\n"
            "2. 'गाड़ी संख्या [spelled train number], [translated train name], कोयंबटूर जंक्शन से [translated via] के रास्ते [translated destination] जाने वाली रेल, प्लेटफार्म नंबर [platform] से [Spoken-word-time] प्रस्थान करेगी।'\n"
            "3. 'हम आपको एक आरामदायक और सुरक्षित यात्रा की शुभकामनाएँ देते हैं।'\n\n"
            "Express the departure time (e.g., 19:30) as follows:\n"
            "  • Tamil  : 'பத்தொன்பது மணி முப்பது நிமிடங்களுக்கு'\n"
            "  • English: 'nineteen hours thirty minutes'\n"
            "  • Hindi  : 'उन्नीस बजकर तीस मिनट'"
        )

    # 4. TERMINATING STATUS — Enforces terminating announcement structure
    elif status == "terminating":
        status_label = "TERMINATING"
        delay_line   = ""
        status_instruction = (
            f"This is a TERMINATING train public announcement. The train is arriving at Coimbatore Junction "
            f"on Platform {platform} at {arrival_time}. "
            "CRITICAL RULES:\n"
            "- Do NOT mention 'This train terminates at Coimbatore Junction' or any equivalent phrase in any language.\n"
            "- Treat this exactly like a standard on-time arrival announcement.\n"
            "- Translate all proper nouns (Train Name, Origin, Destination, Via stations) into the target language script (Tamil/Hindi). Do NOT leave them in English.\n\n"
            "The English announcement MUST follow this EXACT structure:\n"
            "  'For the kind attention of passengers, train number [spelled digits], [Train Name], from [Origin] to [Destination], "
            "is expected to arrive on Platform [platform] at [spoken-word time]. Thank you for traveling with Indian Railways.'\n\n"
            "Use the FOLLOWING EXACT STRUCTURE for Tamil and Hindi:\n\n"
            "TAMIL STRUCTURE:\n"
            "1. 'பயணிகளின் கனிவான கவனத்திற்கு,'\n"
            "2. 'ரயில் எண் [spelled train number], [translated train name], [translated origin]லிருந்து [translated via] வழியாக [translated destination] செல்லும் ரயில்,'\n"
            f"3. 'பிளாட்பார்ம் எண் {platform} இல் [Spoken-word-time] வந்து சேரும்.'\n"
            "4. 'இந்திய ரயில்வேயில் பயணிக்கும் உங்களுக்கு நன்றி.'\n\n"
            "HINDI STRUCTURE:\n"
            "1. 'यात्रियों कृपया ध्यानार्थ,'\n"
            "2. 'गाड़ी संख्या [spelled train number], [translated train name], [translated origin] से [translated via] के रास्ते [translated destination] जाने वाली रेल,'\n"
            f"3. 'प्लेटफार्म नंबर {platform} पर [Spoken-word-time] आएगी।'\n"
            "4. 'भारतीय रेलवे में यात्रा करने के लिए धन्यवाद।'\n\n"
            "Express the arrival time (e.g., 21:37) as follows consistently in all three languages:\n"
            "  • Tamil  : 'இருபத்தி ஒரு மணி முப்பத்தி ஏழு நிமிடங்களுக்கு'\n"
            "  • English: 'twenty-one hours thirty-seven minutes'\n"
            "  • Hindi  : 'इक्कीस बजकर सैंतीस मिनट'"
        )

    # 5. ON-TIME STATUS — Enforces standard 24h arrival time announcement
    else:
        status_label = "ON TIME"
        delay_line   = ""
        status_instruction = (
            "The train is arriving on schedule. State the exact arrival time in 24-hour spoken-word format. "
            "CRITICAL: Translate all proper nouns (Train Name, Origin, Destination, Via stations) into the target language script (Tamil/Hindi). Do NOT leave them in English.\n\n"
            "Use the FOLLOWING EXACT STRUCTURE for Tamil and Hindi:\n"
            "TAMIL STRUCTURE:\n"
            "1. 'பயணிகளின் கனிவான கவனத்திற்கு,'\n"
            "2. 'ரயில் எண் [spelled train number], [translated train name], [translated origin]லிருந்து [translated via] வழியாக [translated destination] செல்லும் ரயில்,'\n"
            f"3. 'பிளாட்பார்ம் எண் {platform} இல் [Spoken-word-time] வந்து சேரும்.'\n"
            "4. 'இந்திய ரயில்வேயில் பயணிக்கும் உங்களுக்கு நன்றி.'\n\n"
            "HINDI STRUCTURE:\n"
            "1. 'यात्रियों कृपया ध्यानार्थ,'\n"
            "2. 'गाड़ी संख्या [spelled train number], [translated train name], [translated origin] से [translated via] के रास्ते [translated destination] जाने वाली  रेल,'\n"
            f"3. 'प्लेटफार्म नंबर {platform} पर [Spoken-word-time] आएगी।'\n"
            "4. 'भारतीय रेलवे में यात्रा करने के लिए धन्यवाद।'\n\n"
            "Express the time (e.g., 18:09) as follows consistently in all three languages:\n"
            "  • Tamil  : 'பதினெட்டு மணி ஒன்பது நிமிடங்களுக்கு'\n"
            "  • English: 'eighteen hours nine minutes'\n"
            "  • Hindi  : 'अठारह बजकर नौ मिनट'"
        )

    return {
        "status_label":       status_label,
        "status_instruction": status_instruction,
        "delay_line":         delay_line,
    }

def _load_prompt(train_data: dict) -> str:
    """Load the base announcement template and inject situation-specific context."""
    with open(PROMPT_PATH, "r", encoding="utf-8") as f:
        template = f.read()

    status_ctx = _build_status_context(train_data)

    return template.format(
        train_name         = train_data.get("train_name", "Unknown Train"),
        train_no           = train_data.get("train_no", "00000"),
        train_no_spelled   = _spell_train_number(train_data.get("train_no", "00000")),
        origin             = train_data.get("origin", "Origin Station"),
        destination        = train_data.get("destination", "Destination Station"),
        via                = train_data.get("via", ""),
        platform           = train_data.get("platform", "3"),
        arrival_time       = train_data.get("arrival_time") or "N/A",
        departure_time     = train_data.get("departure_time") or "N/A",
        status_label       = status_ctx["status_label"],
        status_instruction = status_ctx["status_instruction"],
        delay_line         = status_ctx["delay_line"],
    )

def _call_gemini(prompt: str, train_no: str, status: str) -> str:
    """Make an API call to Google Gemini."""
    if not GEMINI_API_KEY or "your_gemini" in GEMINI_API_KEY:
        raise ValueError("Gemini API key is unconfigured.")

    client = genai.Client(api_key=GEMINI_API_KEY)
    print(f"[llm_service] Calling Gemini ({GEMINI_MODEL}) for {train_no} [{status}].")
    
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )
    return response.text

def _call_groq(prompt: str, train_no: str, status: str) -> str:
    """Make an API call to Groq (Fallback)."""
    if not GROQ_API_KEY or "your_groq" in GROQ_API_KEY:
        raise ValueError("Groq API key is unconfigured.")

    client = Groq(api_key=GROQ_API_KEY)
    print(f"[llm_service] Calling Groq ({GROQ_MODEL}) for {train_no} [{status}].")
    
    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,  # Keep it technical and consistent
    )
    return completion.choices[0].message.content

def generate_announcements(train_data: dict) -> dict:
    """
    Orchestrate the announcement generation process.
    Tries Gemini first, falls back to Groq if Gemini fails or is unconfigured.
    """
    prompt = _load_prompt(train_data)
    train_no = train_data.get('train_no', '00000')
    status = train_data.get('status', 'unknown')
    raw_response = None
    error_logs = []

    # 1. Try Gemini
    try:
        raw_response = _call_gemini(prompt, train_no, status)
        print(f"[llm_service] Received response from Gemini.")
    except Exception as e:
        error_logs.append(f"Gemini error: {e}")
        print(f"[llm_service] Gemini failed: {e}")

    # 2. Try Groq as Fallback
    if not raw_response:
        try:
            print(f"[llm_service] Attempting fallback to Groq...")
            raw_response = _call_groq(prompt, train_no, status)
            print(f"[llm_service] Received response from Groq.")
        except Exception as e:
            error_logs.append(f"Groq error: {e}")
            print(f"[llm_service] Groq fallback failed: {e}")

    if not raw_response:
        raise ValueError(f"Generation failed on all providers: {'; '.join(error_logs)}")

    # Clean and validate the JSON returned by the LLM
    parsed = clean_llm_output(raw_response)
    is_valid, error = validate_response(parsed)

    if not is_valid:
        raise ValueError(f"AI response validation failed: {error}")

    # Ensure internal field consistency (Force compact number for UI/History)
    parsed["train_number"] = train_no.replace(" ", "")
    parsed.setdefault("train_name", train_data.get("train_name", ""))

    return parsed
