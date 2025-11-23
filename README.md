# AI Interview Practice Partner

Lightweight mock interview web app using FastAPI and a Generative Model API (Gemini / Google Generative Language).

**Features**
- Role selection: Software Engineer, Sales, Product Manager, Retail Associate
- Text chat UI with follow-up questions
- End interview by typing `end interview` to receive structured feedback
- Transcripts and feedback saved to `transcripts/` as JSON

**Prerequisites**
- Python 3.10+
- A Gemini / Google Generative API key and endpoint. Set `GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_API_URL` in `.env` or as environment variables.

**Install**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Run (development)**

```powershell
# From project root (where README.md is located)
# Export your key in the current session (recommended) or populate `.env`.
$env:GEMINI_API_KEY = 'AIza-REPLACE_WITH_YOUR_KEY'
$env:GEMINI_MODEL = 'models/gemini-2.5-flash'
$env:GEMINI_API_URL = 'https://generativelanguage.googleapis.com/v1beta2'
$env:GEMINI_TEMPERATURE = '0.3'  # optional
uvicorn app:app --reload --host 127.0.0.1 --port 8001
```

Open your browser at http://localhost:8001

**Notes**
- Default model used by the scaffold: `models/gemini-2.5-flash`. Adjust `GEMINI_MODEL` if you use a different provider or model name.
- `GEMINI_API_URL` should be the base URL (no trailing `/models`); the app appends `/{model}:generateMessage` automatically.
- If you prefer not to export vars in the shell, copy `.env.example` to `.env` and fill values locally (do not commit `.env`).

**Quick API examples (PowerShell)**

```powershell
# Start a session
$start = Invoke-RestMethod -Uri http://127.0.0.1:8001/start -Method Post -ContentType 'application/json' -Body (@{ role = 'Software Engineer' } | ConvertTo-Json)
$start.session_id

# Send a message
$reply = Invoke-RestMethod -Uri http://127.0.0.1:8001/message -Method Post -ContentType 'application/json' -Body (@{ session_id = $start.session_id; message = 'Tell me about a time you led a project.' } | ConvertTo-Json)
$reply.assistant_message

# End interview (receives structured feedback and transcript path)
$end = Invoke-RestMethod -Uri http://127.0.0.1:8001/message -Method Post -ContentType 'application/json' -Body (@{ session_id = $start.session_id; message = 'end interview' } | ConvertTo-Json)
$end.feedback | ConvertTo-Json -Depth 5
```

**Security & Production**
- Do not commit your API keys. Use environment variables or a secure secret store in production.
- Replace the in-memory `SESSIONS` store with a persistent store (Redis/DB) for multi-process deployments.
- Add authentication, rate-limiting, and input validation when exposing the app publicly.

**TODO**
- Add user accounts and persistent session storage
- Improve prompt design and few-shot examples
- Add streaming responses for a more natural chat feel