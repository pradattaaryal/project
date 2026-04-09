import requests
from fastapi import APIRouter, HTTPException, Query

from src.config.settings import settings
from src.models.job import JobListResponse
from src.services.job_service import fetch_jobs_api

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=JobListResponse)
def get_jobs(
    query: str = Query(default=settings.DEFAULT_QUERY),
    location: str = Query(default=settings.DEFAULT_LOCATION),
    limit: int = Query(default=10, ge=1, le=50),
):
    try:
        jobs = fetch_jobs_api(limit=limit, query=query, location=location)
        return JobListResponse(count=len(jobs), jobs=jobs)
    except requests.HTTPError as exc:
        status_code = exc.response.status_code if exc.response else 502
        upstream_text = ""
        if exc.response is not None:
            upstream_text = (exc.response.text or exc.response.reason or "").strip()[:300]
        raise HTTPException(
            status_code=status_code,
            detail=f"SERP API error ({status_code}): {upstream_text or str(exc)}"
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to fetch jobs: {exc}"
        )