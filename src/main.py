from fastapi import FastAPI
from src.routers.health import router as health_router
from src.routers.jobs import router as jobs_router
from src.routers.acquisition import router as acquisition_router

app = FastAPI(
    title="Google Jobs SERP API",
    description="FastAPI service for fetching Google Jobs via SERP API",
    version="1.0.0",
)

app.include_router(health_router)
app.include_router(jobs_router)
app.include_router(acquisition_router)