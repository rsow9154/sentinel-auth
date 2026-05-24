from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uvicorn

from auth import router as auth_router
from anomaly import AnomalyDetector
from models import LoginAttempt, AnomalyReport

detector = AnomalyDetector()

@asynccontextmanager
async def lifespan(app: FastAPI):
    detector.train()
    print("✅ Modèles IA chargés")
    yield

app = FastAPI(
    title="SENTINEL-AUTH",
    description="MFA & Détection d'anomalies IA — Hackathon AI-DAY 2024",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/auth", tags=["Authentication"])

@app.get("/")
async def root():
    return {"status": "running", "service": "SENTINEL-AUTH"}

@app.get("/health")
async def health():
    return {"status": "ok", "models_loaded": detector.is_trained}

@app.post("/analyze", response_model=AnomalyReport)
async def analyze(attempt: LoginAttempt):
    report = detector.analyze(attempt)
    return report

@app.get("/stats")
async def stats():
    return detector.get_stats()

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
