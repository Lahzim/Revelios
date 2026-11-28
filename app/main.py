"""FastAPI entry point. Owner: integrator. DO NOT EDIT: add endpoints in your own router file.

Run:  uvicorn app.main:app --reload --port 8000
"""
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from db import store  # noqa: E402
from engine.router import router as engine_router  # noqa: E402  (P2)
from grader.router import router as grader_router  # noqa: E402  (P3)
from voice.router import router as voice_router  # noqa: E402  (P1)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    store.init_db()
    yield


app = FastAPI(title="Bedside", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "mock": os.getenv("MOCK", "0") == "1"}


app.include_router(engine_router)
app.include_router(voice_router)
app.include_router(grader_router)
