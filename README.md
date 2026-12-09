# TravelMind AI

**Five Intelligent Agents. One Perfect Journey.**

TravelMind AI is a full-stack, multi-agent travel planning web application built with **Python**, **Flask**, **Google Gemini (`google-genai`)**, **Pydantic**, **SQLite / SQLAlchemy**, **ReportLab**, and a bespoke editorial **HTML5 / CSS3 / JavaScript** frontend.

All five agents are implemented using modular, framework-free Python classes and `ThreadPoolExecutor`—no LangChain, LangGraph, CrewAI, or AutoGen.

---

## Five-Agent Architecture

| Agent | File | Core Responsibility |
| :--- | :--- | :--- |
| **1. Destination Agent** | `agents/destination_agent.py` | Evaluates traveler interests, origin, and dates to suggest suitable destinations, attractions, and seasonal suitability. |
| **2. Budget Agent** | `agents/budget_agent.py` | Gathers unit cost assumptions and calculates **every** total, share, surplus/overage, and per-person average strictly in Python. |
| **3. Hotel Agent** | `agents/hotel_agent.py` | Curates neighborhood accommodation profiles with transparent estimate disclaimers (never invents live availability or fake reviews). |
| **4. Itinerary Agent** | `agents/itinerary_agent.py` | Organizes balanced Morning, Afternoon, and Evening plans matched to exact ISO travel dates without overcrowding. |
| **5. Coordinator Agent** | `agents/coordinator_agent.py` | Orchestrates Destination first, dispatches Budget, Hotel, and Itinerary in parallel via `ThreadPoolExecutor`, catches per-agent errors honestly, and detects conflicts. |

---

## Project Structure

```text
project travel/
├── app.py                     # Flask app, 8 page routes, REST & async polling APIs
├── config.py                  # Environment configuration (.env loader)
├── requirements.txt           # Minimal pinned dependencies
├── .env / .env.example        # Environment variables (API key never hardcoded)
├── agents/
│   ├── destination_agent.py   # Agent 1
│   ├── budget_agent.py        # Agent 2
│   ├── hotel_agent.py         # Agent 3
│   ├── itinerary_agent.py     # Agent 4
│   └── coordinator_agent.py   # Agent 5 (Controller)
├── services/
│   ├── gemini_service.py      # Reusable Google Gemini client + JSON schema parser
│   ├── pdf_service.py         # Branded ReportLab PDF generator
│   └── validation_service.py  # Pydantic input & output schemas
├── models/
│   └── trip.py                # SQLAlchemy Trip ORM model
├── database/
│   └── db.py                  # SQLite engine & session helper
├── prompts/
│   └── agent_prompts.py       # Organized system & user prompt builders
├── templates/                 # 8 responsive HTML pages
├── static/                    # Editorial CSS, JS orchestration/charts, SVG assets
├── generated_reports/         # Exported PDF reports
└── tests/                     # Pytest test suite
```

---

## Installation & Setup

### 1. Create and Activate a Virtual Environment (Recommended)

On **Windows (PowerShell)**:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On **macOS / Linux**:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` (already created locally for convenience) and add your Google Gemini API key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash
DEMO_MODE=false
```

> **Demo Mode:** If `GEMINI_API_KEY` is omitted or empty, TravelMind AI automatically runs in **clearly labelled Demo Mode**, producing realistic sample multi-agent plans while explicitly flagging them as sample data in the UI, API JSON, and PDF dossier.

---

## Running the Application

Start the Flask server:

```bash
python app.py
```

Then open your browser at:

`http://127.0.0.1:5000`

### Available Website Pages

- `/` — **Home Page** (Hero + Journey Search Experience + Presets)
- `/plan` — **Plan Your Trip** (Full travel preferences form)
- `/dashboard` — **AI Planning Dashboard** (Real-time 5-agent Command Center)
- `/destinations` — **Destination Results** (Discovery Gallery + Hotel Recommendations)
- `/budget` — **Budget Dashboard** (Interactive SVG charts + Python ledger)
- `/itinerary` — **Itinerary Page** (Day-wise timeline)
- `/passport` — **My Travel Passport** (Saved SQLite trips + PDF downloads + Delete)
- `/about` — **About Page** (Five-agent architecture diagram & tech stack)

### Key API Endpoints

- `GET /api/health` — System, DB, and AI mode check
- `POST /api/plan-trip` — Synchronous multi-agent travel planning JSON endpoint
- `POST /api/plan-trip/async` — Starts background multi-agent job for live status tracking
- `GET /api/plan-status/<job_id>` — Live status (`waiting`, `processing`, `completed`, `failed`) & final plan
- `POST /api/trips` — Save trip plan to SQLite
- `GET /api/trips` — List all saved trips
- `GET /api/trip/<id>` — Retrieve a saved trip
- `DELETE /api/trip/<id>` — Delete a saved trip
- `GET /api/download-pdf/<id>` — Download ReportLab PDF report

---

## Running Tests

Execute the automated test suite with `pytest`:

```bash
python -m pytest -v
```

---

## Deploying to Render (Free Tier)

1. Push the repository to GitHub (`.env`, `*.db`, `__pycache__/`, and `generated_reports/*.pdf` are excluded by `.gitignore`).
2. In Render, create a **New Web Service** connected to your GitHub repository:
   - **Environment / Runtime:** `Python 3`
   - **Root Directory:** *(leave blank if files are at repository root)*
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 120`
3. Add **Environment Variables** in the Render dashboard:
   - `GEMINI_API_KEY` = your Google Gemini API key
   - `GEMINI_MODEL` = `gemini-3.5-flash-lite`
   - `GEMINI_FALLBACK_MODEL` = `gemini-3.1-flash-lite,gemini-3.5-flash`
   - `DEMO_MODE` = `false`
   - `SECRET_KEY` = any strong random secret string
   - `PYTHON_VERSION` = `3.11.9`
4. **SQLite Note on Render Free:** Render Free uses an ephemeral filesystem—saved trips in `travelmind.db` and generated PDFs are reset whenever the service restarts or redeploys. For persistent storage across deploys, attach a Render Disk (paid plans) or configure `DATABASE_URL` to a managed PostgreSQL instance.

