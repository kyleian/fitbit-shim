"""
FastAPI application entry point.
"""
import asyncio
import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.db.session import init_db
from app.api import auth, nutrition, jobs
from app.worker import run_worker

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()
    worker_task = asyncio.create_task(run_worker())
    yield
    # Shutdown
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="fitbit-shim",
    description=(
        "Persists macro/nutrition data from Gemini and reliably uploads it to Fitbit. "
        "Failed uploads are retried automatically with exponential backoff."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(nutrition.router)
app.include_router(jobs.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
