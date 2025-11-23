import os
import uuid
import json
import time
import random
import traceback
from typing import Dict, Any
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

from prompts import get_system_prompt, FOLLOW_UP_RULES, FEEDBACK_PROMPT_SYSTEM, ROLES

# Simple in-memory session store. In production, replace with persistent store (Redis/DB).
SESSIONS: Dict[str, Dict[str, Any]] = {}

# Configure Gemini API with API key only
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("ERROR: GEMINI_API_KEY environment variable is required")

genai.configure(api_key=GEMINI_API_KEY)

# Model configuration
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.7"))
GEMINI_MAX_TOKENS = int(os.getenv("GEMINI_MAX_TOKENS", "512"))

TRANSCRIPTS_DIR = "transcripts"
os.makedirs(TRANSCRIPTS_DIR, exist_ok=True)

app = FastAPI(title="AI Interview Practice Partner")

# Serve static frontend assets
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=JSONResponse)
async def root(request: Request):
    """Serve the main application page."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/start")
async def start(payload: Dict[str, Any]):
    """
    Start a new interview session.
    Expects JSON: {"role": "Software Engineer"}
    Returns: {"session_id": "...", "assistant_message": "..."}
    """
    role = (payload or {}).get("role")
    if not role:
        raise HTTPException(status_code=400, detail="Missing role in request body")

    if role not in ROLES:
        raise HTTPException(status_code=400, detail=f"Unknown role: {role}")

    session_id = str(uuid.uuid4())
    system_prompt = get_system_prompt(role)
    assistant_intro = (
        f"Hello — I'll be your {role} interviewer. We'll run a mock interview."
        " Answer naturally. Say 'end interview' when you'd like feedback and to finish."
    )

    # Conversation history stored as ChatCompletion messages
    messages = [
        {"role": "user", "content": system_prompt + "\n\n" + FOLLOW_UP_RULES},
        {"role": "model", "content": assistant_intro},
    ]

    SESSIONS[session_id] = {
        "role": role,
        "messages": messages,
        "created_at": time.time(),
    }

    return {"session_id": session_id, "assistant_message": assistant_intro}


@app.post("/Message")
async def message_caps(payload: Dict[str, Any]):
    """Compatibility endpoint for capitalized path."""
    return await message(payload)


@app.post("/message")
async def message(payload: Dict[str, Any]):
    """
    Send a user message and receive the interviewer's reply.
    Expects JSON: {"session_id": "...", "message": "..."}
    """
    session_id = (payload or {}).get("session_id")
    user_text = (payload or {}).get("message", "").strip()

    if not session_id or session_id not in SESSIONS:
        raise HTTPException(status_code=400, detail="Invalid or missing session_id")

    if not user_text:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    session = SESSIONS[session_id]

    # End interview flow
    if user_text.lower() == "end interview":
        feedback = await _generate_feedback(session_id)
        transcript_path = _save_transcript(session_id, session, feedback)
        del SESSIONS[session_id]
        return {"ended": True, "feedback": feedback, "transcript_path": transcript_path}

    # Normal messaging flow: append user message and get assistant reply
    session_messages = session["messages"]
    session_messages.append({"role": "user", "content": user_text})

    try:
        assistant_text = _call_gemini_model(session_messages)
    except Exception as e:
        print(f"[Error in message handler] {str(e)}")
        traceback.print_exc()
        assistant_text = "I encountered an issue processing your response. Could you try again?"

    session_messages.append({"role": "model", "content": assistant_text})

    return {"ended": False, "assistant_message": assistant_text}


async def _generate_feedback(session_id: str) -> Dict[str, Any]:
    """Generate structured feedback from the conversation using Gemini."""
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=400, detail="Session not found for feedback")

    # Build conversation text
    conversation_text = []
    for m in session["messages"]:
        role = m["role"]
        content = m["content"]
        conversation_text.append(f"[{role.upper()}] {content}")

    user_prompt = (
        "Please produce structured performance feedback for the interview transcript below. "
        "Return JSON with keys: summary, strengths, improvements, tips, practice_questions. "
        "Be concise, actionable, and specific to the candidate's answers.\n\n"
        "Transcript:\n" + "\n".join(conversation_text)
    )

    messages = [
        {"role": "user", "content": FEEDBACK_PROMPT_SYSTEM + "\n\n" + user_prompt},
    ]

    try:
        feedback_text = _call_gemini_model(messages, max_tokens=700)

        # Attempt to parse JSON
        try:
            feedback_json = json.loads(feedback_text)
        except Exception:
            feedback_json = {"raw": feedback_text}

    except Exception as e:
        print(f"[Error generating feedback] {str(e)}")
        feedback_json = {
            "summary": "Feedback generation encountered an issue",
            "strengths": ["Good attempt"],
            "improvements": ["Try to be more specific in answers"],
            "tips": ["Practice more technical questions"],
            "practice_questions": ["Tell me about your recent projects"],
            "error": str(e),
        }

    return feedback_json


def _save_transcript(session_id: str, session: Dict[str, Any], feedback: Dict[str, Any]) -> str:
    """Save interview transcript to file."""
    payload = {
        "session_id": session_id,
        "role": session.get("role"),
        "created_at": session.get("created_at"),
        "messages": session.get("messages"),
        "feedback": feedback,
    }

    filename = f"{int(time.time())}_{session_id}.json"
    path = os.path.join(TRANSCRIPTS_DIR, filename)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return path


def _get_safe_fallback(reason: str = "") -> str:
    """
    Generate a safe fallback response when Gemini fails or returns empty.

    Args:
        reason: Optional reason for the fallback (for logging)

    Returns:
        A natural-sounding fallback message
    """
    fallbacks = [
        "That's an interesting question! Could you rephrase it or provide more context?",
        "I'd like to explore that further. Can you tell me more about your thinking on this?",
        "Let me ask you this differently - what would you say are the key considerations here?",
        "I didn't quite catch that. Could you give me a specific example?",
        "Interesting perspective! Can you walk me through your approach to solving this?",
        "Let's approach this from another angle. What experience do you have with this?",
        "That's valuable input. Can you elaborate on your experience with this?",
        "I see. How would you handle a more complex scenario with these requirements?",
    ]

    selected = random.choice(fallbacks)

    if reason:
        print(f"[Fallback] Using safe response due to: {reason}")

    return selected


def _call_gemini_model(messages: list, max_tokens: int = None) -> str:
    """
    Robustly call Gemini API with comprehensive error handling and fallbacks.

    Args:
        messages: List of message dicts with 'role' and 'content'
        max_tokens: Maximum output tokens (defaults to GEMINI_MAX_TOKENS)

    Returns:
        Model's text response or a safe fallback message
    """
    if max_tokens is None:
        max_tokens = GEMINI_MAX_TOKENS

    try:
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            generation_config={
                "temperature": GEMINI_TEMPERATURE,
                "max_output_tokens": max_tokens,
            },
        )

        # Handle single vs multi-turn messages
        if len(messages) == 1:
            response = model.generate_content(
                messages[0]["content"],
                generation_config={
                    "temperature": GEMINI_TEMPERATURE,
                    "max_output_tokens": max_tokens,
                },
            )
        else:
            chat = model.start_chat(history=[])
            for msg in messages[:-1]:
                if msg["role"] == "user":
                    chat.send_message(msg["content"])
            response = chat.send_message(messages[-1]["content"])

        # Comprehensive response validation
        if response is None:
            return _get_safe_fallback("No response object returned")

        if not hasattr(response, "candidates") or not response.candidates:
            return _get_safe_fallback("No candidates in response")

        candidate = response.candidates[0]

        if not hasattr(candidate, "content") or not candidate.content:
            return _get_safe_fallback("No content in candidate")

        if not hasattr(candidate.content, "parts") or not candidate.content.parts:
            finish_reason = getattr(candidate, "finish_reason", "UNKNOWN")
            return _get_safe_fallback(f"Empty parts (finish_reason: {finish_reason})")

        # Try to extract text from parts
        text_parts = []
        for part in candidate.content.parts:
            if hasattr(part, "text") and part.text:
                text_parts.append(part.text)

        if not text_parts:
            return _get_safe_fallback("No text content in parts")

        result = " ".join(text_parts).strip()

        if not result:
            return _get_safe_fallback("Empty text after joining parts")

        return result

    except ValueError as ve:
        error_msg = str(ve)
        print(f"[ValueError] {error_msg}")
        return _get_safe_fallback(f"ValueError: {error_msg}")

    except AttributeError as ae:
        error_msg = str(ae)
        print(f"[AttributeError] {error_msg}")
        return _get_safe_fallback(f"Response structure error: {error_msg}")

    except Exception as e:
        error_msg = str(e)
        print(f"[Exception] Gemini API failed: {error_msg}")
        traceback.print_exc()

        if "SAFETY" in error_msg.upper() or "FILTER" in error_msg.upper():
            return _get_safe_fallback("Content safety filter triggered")
        elif "RATE" in error_msg.upper():
            return _get_safe_fallback("Rate limit reached - please retry shortly")
        elif "QUOTA" in error_msg.upper():
            return _get_safe_fallback("API quota exceeded")
        elif "AUTH" in error_msg.upper() or "KEY" in error_msg.upper():
            print("[CRITICAL] Authentication error - check GEMINI_API_KEY")
            return _get_safe_fallback("Authentication failed")

        return _get_safe_fallback(f"API error: {error_msg[:50]}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8001, reload=True)
