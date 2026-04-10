import requests
from src.config.settings import settings
import logging
import time
import re

logger = logging.getLogger(__name__)


def _is_no_result_error(message: str | None) -> bool:
    if not message:
        return False
    normalized = message.lower()
    return "hasn't returned any results" in normalized or "no results" in normalized


def _normalize_serpapi_location(location: str | None) -> str | None:
    """
    Map labels the Google Jobs engine rejects to broader geo strings SerpAPI accepts:
    English \"… Ward\", \"Metro City Subward\" (e.g. Sapporo City Chuo Ward), etc.
    """
    if not location:
        return None
    s = location.strip()
    if not s:
        return None

    work = s
    had_ward = bool(re.search(r"\bward\s*$", work, flags=re.I))
    if had_ward:
        work = re.sub(r"\s*,?\s*ward\s*$", "", work, flags=re.I).strip()

    # e.g. "Sapporo City Chuo" or "Sapporo City Chuo, Japan" -> "Sapporo, Japan"
    m_city = re.match(r"^(.+?)\s+City\s+.+$", work, flags=re.I)
    if m_city:
        metro = m_city.group(1).strip()
        if metro:
            return f"{metro}, Japan"

    if had_ward and work:
        return f"{work}, Japan"

    return work


def fetch_jobs_api(limit=10, query=None, location=None, retries=3):
    """
    Fetch Google Jobs from SerpAPI.
    """
    query = query or settings.DEFAULT_QUERY
    location = location or settings.DEFAULT_LOCATION
    return _fetch_jobs_serpapi(
        limit=limit,
        query=query,
        location=location,
        retries=retries,
    )


def _fetch_jobs_serpapi(limit=10, query=None, location=None, retries=3):
    if not settings.SERPAPI_KEY:
        raise Exception("SERPAPI_KEY is missing in environment")

    location = _normalize_serpapi_location(location)

    base_params = {
        "engine": "google_jobs",
        "q": query,
        "hl": settings.DEFAULT_LANGUAGE,
        "google_domain": f"google.{settings.DEFAULT_DOMAIN}",
        "api_key": settings.SERPAPI_KEY,
    }
    if settings.DEFAULT_COUNTRY:
        base_params["gl"] = settings.DEFAULT_COUNTRY
    # SerpAPI can return no results for narrower geo filters.
    param_variants = [
        {**base_params, "location": location} if location else {**base_params},
        {**base_params},
    ]

    last_data = None
    for params in param_variants:
        try_next_variant = False
        for attempt in range(1, retries + 1):
            try:
                response = requests.get(
                    settings.SERPAPI_URL,
                    params=params,
                    timeout=60,
                )
                response.raise_for_status()
                data = response.json()
                last_data = data
                jobs = _extract_serpapi_jobs(data, limit)
                if jobs:
                    return jobs
                # If SerpAPI says no results, try broader variant.
                if data.get("error"):
                    if _is_no_result_error(data.get("error")):
                        return []
                    logger.info(
                        "SerpAPI returned no results for params location=%s q=%s",
                        params.get("location"),
                        params.get("q"),
                    )
                    break
                return jobs
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else None
                response_preview = ""
                if exc.response is not None and exc.response.text:
                    response_preview = exc.response.text[:300]
                logger.warning(
                    "SerpAPI attempt %s failed: status=%s body=%s",
                    attempt,
                    status,
                    response_preview,
                )
                if status is not None and 500 <= status < 600:
                    time.sleep(2)
                    continue
                # Some SerpAPI locations return 400 for google_jobs.
                # Fall back to the broader query variant without `location`.
                if status == 400 and params.get("location"):
                    try_next_variant = True
                    break
                raise
            except requests.RequestException as exc:
                logger.warning(f"SerpAPI attempt {attempt}: Network error {exc}")
                time.sleep(2)
        if try_next_variant:
            continue
    if isinstance(last_data, dict) and last_data.get("error"):
        if _is_no_result_error(last_data.get("error")):
            return []
        logger.warning("SerpAPI final no-result message: %s", last_data.get("error"))
    raise Exception("Failed to fetch jobs from SerpAPI after retries")


def _first_non_empty(*values):
    for value in values:
        if value:
            return value
    return None


def _extract_serpapi_jobs(data: dict, limit: int) -> list[dict]:
    raw_jobs = data.get("jobs_results", []) or []
    jobs: list[dict] = []
    for job in raw_jobs[:limit]:
        description = _first_non_empty(
            job.get("description"),
            job.get("snippet"),
        ) or ""
        jobs.append(
            {
                "title": _first_non_empty(job.get("title"), job.get("job_title")),
                "company": _first_non_empty(job.get("company_name"), job.get("company")),
                "location": _first_non_empty(job.get("location"), job.get("job_location")),
                "minimum_qualifications": _extract_minimum_qualifications(description),
                "url": _first_non_empty(
                    job.get("related_links", [{}])[0].get("link") if isinstance(job.get("related_links"), list) and job.get("related_links") else None,
                    job.get("link"),
                    job.get("apply_options", [{}])[0].get("link") if isinstance(job.get("apply_options"), list) and job.get("apply_options") else None,
                ),
                "posted_date": _first_non_empty(job.get("detected_extensions", {}).get("posted_at"), job.get("posted_at")),
            }
        )
    return jobs


def _extract_company_from_title(title: str | None) -> str | None:
    if not title:
        return None
    # Common format: "Role - Company"
    if " - " in title:
        return title.split(" - ", 1)[1].strip()
    return "Google" if "google" in title.lower() else None


def _extract_location(text: str) -> str | None:
    if not text:
        return None
    match = re.search(r"(?:Location|Locations?)\s*:\s*([^.;|]+)", text, flags=re.I)
    if match:
        return match.group(1).strip()
    return None


def _extract_minimum_qualifications(text: str) -> str | None:
    if not text:
        return None
    match = re.search(
        r"Minimum qualifications?\s*[:\-]?\s*([^.;|]+)",
        text,
        flags=re.I,
    )
    if match:
        return match.group(1).strip()
    return None