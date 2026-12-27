#!/usr/bin/env bash
# Starts the API (8000) and the web app (3000). Run from the project root.
python -m uvicorn backend.main:app --port 8000 &
cd frontend && npm install && npm run dev
