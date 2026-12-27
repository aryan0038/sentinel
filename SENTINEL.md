# SENTINEL — setup

Two processes: a Python API (the original research code behind FastAPI) and a Next.js web app.

## Run (two terminals, from the project root)
```
# Terminal 1 — API
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --port 8000

# Terminal 2 — web app (needs Node 18+)
cd frontend
npm install
npm run dev
```
Open http://localhost:3000. Optional: `NEXT_PUBLIC_API_URL` in `frontend/.env.local` if the API is elsewhere.

## Migration map
| Streamlit page | New page | API |
|---|---|---|
| Overview | /overview | GET /api/overview |
| Live replay | /replay | GET /api/replay |
| Upload | /upload | POST /api/upload, /api/upload/sample/{kms\|stratus} |
| Evidence | /evidence | GET /api/evidence |
| Limitations | /limitations | GET /api/limits |

The original `app/app.py` (Streamlit) is untouched. Models, thresholds, features and evaluation code in `src/` are unchanged (`engine.score_upload` gained an optional `return_details` flag; default behaviour is identical).

## Honesty notes
- Replay is recorded public data, interleaved from different environments. It is not live AWS monitoring.
- Upload runs the real pipeline: learns from first 35%, calibrates on next 15%, scores last 50%. Max 60 MB, in memory, never stored.
- Fonts load from Google Fonts; offline it falls back to system fonts.
- Three.js was not used; the network animation is a lightweight canvas.
