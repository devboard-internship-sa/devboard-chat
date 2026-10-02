# DevBoard Chat — AI Analytics Assistant

A standalone FastAPI service that adds a conversational AI assistant to DevBoard projects. Users can ask natural-language questions about sprint progress, team velocity, board state, and individual activity, and can create or update tickets and labels through chat — all backed by live data from the issue tracker.

Built with **FastAPI**, **Google Gemini**, and **Model Context Protocol (MCP)**.

---

## Requirements & Setup

### 1. Prerequisites

- Python 3.12+
- A running instance of `devboard-issue-tracker`
- A Google Gemini API key

### 2. Create and Activate Virtual Environment

```bash
# Create virtual environment
python -m venv .venv

# Activate on Linux / macOS
source .venv/bin/activate

# Activate on Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Activate on Windows (CMD)
.venv\Scripts\activate.bat
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## Environment Configuration

### 1. Copy the environment file

```bash
cp .env.exemple .env
```

### 2. Update `.env`

```env
INTERNAL_SERVICE_SECRET=your_internal_secret_min_32_chars
DEVBOARD_ISSUE_TRACKER_URL=http://localhost:8000
GEMINI_API_KEY=your_gemini_api_key
```

| Variable | Description |
|---|---|
| `INTERNAL_SERVICE_SECRET` | Shared secret used to authenticate requests from `devboard-issue-tracker` |
| `DEVBOARD_ISSUE_TRACKER_URL` | Base URL of the issue tracker service |
| `GEMINI_API_KEY` | Google Gemini API key |

## Running the Server

Start the server on port `8006`:

```bash
uvicorn app.main:app --reload --port 8006
```

The service will be live at `http://127.0.0.1:8006`.

Interactive API docs (Swagger UI) will be available at `http://127.0.0.1:8006/docs`.

---

## How It Works

Requests come in from `devboard-issue-tracker` with the user's JWT forwarded. The chat service maintains a persistent Gemini session per `(project, user)` pair, so conversation context is preserved across messages. Gemini calls MCP tools as needed to fetch live data or write to the issue tracker on the user's behalf, and always asks for confirmation before creating or modifying anything.
