# Multiplayer Deployment Guide

## Local Development

### Backend
- Install dependencies: `pip install -r requirements.txt`
- Run API: `uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000`

### Frontend
- Install Node dependencies in `frontend/`
- Run app with `VITE_API_URL` pointing at backend (default `http://localhost:8000`)
- Start dev server: `npm run dev`

## Docker Compose
- Build and run both services:
  - `docker compose up --build`
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`

## Cloud Deployment

### Recommended Split
- Frontend: Vercel (static React app)
- Backend: Railway, Render, or Fly.io (FastAPI service)
- Database: Managed Postgres (set `DATABASE_URL`)

### Backend Environment Variables
- `DATABASE_URL`
- `ALLOWED_ORIGINS`
- `ROOM_TTL_SECONDS`

### Frontend Environment Variables
- `VITE_API_URL`

## Health Check
- `GET /health` on backend should return `{"status":"ok"}`
