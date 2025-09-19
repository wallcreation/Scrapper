# Scrapper

A FastAPI-based web service that scrapes quotes from BrainyQuote by topic, streams progress and results over WebSockets, and persists quotes and images to Supabase (database + storage).

## Architecture Overview

- `app/app.py`: FastAPI app initialization, CORS, REST endpoints to start/stop scraping jobs, and a WebSocket endpoint to monitor a job in real time. Persists quotes to Supabase as they arrive.
- `app/jobs.py`: In-memory job manager. Creates background tasks, exposes a queue for streaming messages, and an event for graceful cancellation.
- `app/utils.py`: Playwright-based scraper. Navigates BrainyQuote, extracts quotes, authors, images, and emits progress/results through the queue.
- `app/db.py`: Supabase helpers. Inserts quotes into the `Quotes` table and uploads images to the `images` storage bucket.
- `app/log.py`: Logging utilities shared across the app.
- `main.py`: Entrypoint that runs the FastAPI app with Uvicorn (no auto-reload).
- `pyproject.toml`: Project metadata and dependencies.

## Data Flow

1. Client calls `POST /jobs/start` with a topic (e.g., `"motivational"`).
2. Server starts a background job (`app/jobs.py`) that runs the scraper (`app/utils.py`).
3. The scraper streams messages through an `asyncio.Queue`:
   - `{ "type": "info", "message": str }`
   - `{ "type": "error", "message": str }`
   - `{ "type": "quote", "data": { "quote": str, "author": str, "image_url": str, "quote_url": str | None } }`
   - `{ "type": "end", "message": str }`
   - `{ "type": "result", "data": list[dict] }` (aggregate at the end)
4. Client connects to `WS /jobs/{job_id}/monitor` to receive these messages live.
5. On each `quote` message, the server attempts to insert the quote in Supabase (`app/db.py`). If an image is present, it is uploaded to the `images` bucket, and the public URL is saved.
6. Client can stop the job via `POST /jobs/stop`.

## API Reference

- POST `/jobs/start`
  - Body: `{ "topics": "<topic-slug>" }` (example: `"motivational"`)
  - Response: `{ "job_id": "<uuid>" }`

- POST `/jobs/stop`
  - Body: `{ "job_id": "<uuid>" }`
  - Response: `{ "job_id": "<uuid-or-null>" }`

- WebSocket `/jobs/{job_id}/monitor`
  - Receives the message stream described in Data Flow step 3.

## Requirements

- Python (see Version note below)
- Playwright (Python package) and a browser runtime
- Supabase project with:
  - `Quotes` table
  - `images` storage bucket

### Python Version
- `pyproject.toml` currently specifies `requires-python = "==3.12.10"`.
- Warning: The code was tested in WSL2 (Debian 13) using Python 3.13.
  - If you use Python 3.13, you may wish to adjust `requires-python` accordingly, or create a 3.12.10 virtual environment to match the spec.

## Environment Variables

Create a `.env` file at the project root with:

```
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_key
```

## Installation

1. Create and activate a virtual environment (recommended):
   - Windows (PowerShell):
     ```powershell
     python -m venv .venv
     .venv\Scripts\Activate.ps1
     ```
   - WSL2/Debian:
     ```bash
     python -m venv .venv
     source .venv/bin/activate
     ```

2. Install dependencies:
   ```bash
   pip install -U pip
   pip install .
   ```

3. Install Playwright browsers (Chromium is used):
   ```bash
   python -m playwright install chromium
   ```

## Running the App

- Start the server via the provided entrypoint:
  ```bash
  python main.py
  ```
  This runs Uvicorn with `host=0.0.0.0`, `port=8000`, and `reload=False`.

- Access the app:
  - API root: http://localhost:8000/
  - Interactive docs (Swagger): http://localhost:8000/docs

## Usage Example

1. Start a job (HTTP):
   ```bash
   curl -X POST http://localhost:8000/jobs/start \
     -H "Content-Type: application/json" \
     -d '{"topics":"motivational"}'
   ```
   Response:
   ```json
   { "job_id": "<uuid>" }
   ```

2. Monitor progress/results (WebSocket):
   - Connect your WebSocket client to: `ws://localhost:8000/jobs/<job_id>/monitor`

3. Stop a job (HTTP):
   ```bash
   curl -X POST http://localhost:8000/jobs/stop \
     -H "Content-Type: application/json" \
     -d '{"job_id":"<uuid>"}'
   ```

## Supabase Schema Notes

- Table: `Quotes`
  - Suggested columns: `content` (text), `author` (text), `image_url` (text, nullable), `quote_url` (text, nullable), plus timestamps.
- Storage: Bucket `images`
  - Public access or signed URLs as needed. The app retrieves a public URL after upload.

## Configuration and Customization

- Headless mode: The scraper currently launches Chromium with `headless=False` (see `app/utils.py`). Set to `True` for headless operation in production.
- CORS: `app/app.py` allows all origins. In production, restrict `allow_origins` to trusted domains.
- Logging: Configured in `app/log.py`. Logs to file `app.log` and stdout.

## Troubleshooting

- Playwright errors about missing browsers:
  - Ensure you ran `python -m playwright install chromium`.
- Supabase authentication issues:
  - Verify `SUPABASE_URL` and `SUPABASE_KEY` in `.env`.
- Python version mismatch:
  - If using Python 3.13 on WSL2 as tested, consider updating `pyproject.toml` or using a 3.12.10 venv to match the current spec.

## Tested Environment

- The code was tested on:
  - WSL2 (Windows Subsystem for Linux)
  - Debian 13
  - Python 3.13

Note: Behavior on other platforms/versions may differ. Adjust Python version and dependencies as needed.
