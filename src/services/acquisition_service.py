from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config.settings import settings
from src.services.job_service import fetch_jobs_api


REQUIRED_INPUT_COLUMNS = {"store_name", "city_ward_name"}
OPTIONAL_INPUT_COLUMNS = {"store_id", "business_type", "corporate_number", "store_name_jp", "city_ward_name_jp"}

MEDIA_NAME_RULES = {
    "indeed": "Indeed",
    "baitoru": "Baitoru",
    "townwork": "Townwork",
    "froma": "FromA Navi",
    "recruit": "Recruit",
    "engage": "Engage",
}

BRAND_JP_ALIASES = {
    "familymart": "ファミリーマート",
    "lawson": "ローソン",
    "seven-eleven": "セブンイレブン",
    "7-eleven": "セブンイレブン",
    "mcdonald": "マクドナルド",
}


@dataclass
class ValidationResult:
    valid_records: list[dict[str, Any]]
    skipped_records: list[dict[str, Any]]


def _load_store_file(input_path: str) -> pd.DataFrame:
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file was not found: {input_path}")

    if path.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    else:
        # Priority: UTF-8 then Shift-JIS
        try:
            df = pd.read_csv(path, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="shift_jis")
    return _normalize_columns(df)


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = {}
    for col in df.columns:
        slug = str(col).strip().lower().replace(" ", "_")
        normalized[col] = slug
    df = df.rename(columns=normalized)
    return df


def _build_query(city_ward_name: str, store_name: str, char_limit: int) -> str:
    query = f"{city_ward_name} {store_name}".strip()
    if len(query) <= char_limit:
        return query
    return query[:char_limit].strip()


def _brand_jp_alias(store_name: str) -> str | None:
    lower = store_name.lower()
    for token, alias in BRAND_JP_ALIASES.items():
        if token in lower:
            return alias
    return None


def _build_query_variants(
    city_ward_name: str,
    store_name: str,
    char_limit: int,
    city_ward_name_jp: str | None = None,
    store_name_jp: str | None = None,
) -> list[str]:
    base = _build_query(city_ward_name=city_ward_name, store_name=store_name, char_limit=char_limit)
    suffixes = [s.strip() for s in settings.QUERY_SUFFIXES.split(",") if s.strip()]
    brand_alias = _brand_jp_alias(store_name)

    candidates = [base]
    candidates.extend([f"{base} {suffix}" for suffix in suffixes])
    candidates.extend([f"{store_name} {suffix}" for suffix in suffixes])
    if brand_alias:
        candidates.extend([f"{city_ward_name} {brand_alias} {suffix}" for suffix in suffixes])
        candidates.extend([f"{brand_alias} {suffix}" for suffix in suffixes])
    if city_ward_name_jp and store_name_jp:
        jp_base = _build_query(city_ward_name_jp, store_name_jp, char_limit)
        candidates.append(jp_base)
        candidates.extend([f"{jp_base} {suffix}" for suffix in suffixes])
    elif city_ward_name_jp and brand_alias:
        candidates.extend([f"{city_ward_name_jp} {brand_alias} {suffix}" for suffix in suffixes])

    # Preserve order but deduplicate and enforce char limit.
    unique: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        normalized = candidate[:char_limit].strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique.append(normalized)
    return unique


def _normalize_media_name(url: str | None) -> str | None:
    if not url:
        return None
    lower = url.lower()
    for token, canonical in MEDIA_NAME_RULES.items():
        if token in lower:
            return canonical
    return None


def _validate_records(df: pd.DataFrame) -> ValidationResult:
    missing = REQUIRED_INPUT_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Required columns are missing: {sorted(missing)}")

    skipped: list[dict[str, Any]] = []
    valid: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    for _, row in df.iterrows():
        store_name = str(row.get("store_name", "")).strip()
        city_ward = str(row.get("city_ward_name", "")).strip()
        store_id = str(row.get("store_id", "")).strip() or None

        if not store_name or not city_ward or store_name.lower() == "nan" or city_ward.lower() == "nan":
            skipped.append(
                {
                    "store_id": store_id,
                    "store_name": store_name,
                    "city_ward_name": city_ward,
                    "reason": "blank_or_invalid_value",
                }
            )
            continue

        dedupe_key = (store_name.lower(), city_ward.lower())
        if dedupe_key in seen_keys:
            skipped.append(
                {
                    "store_id": store_id,
                    "store_name": store_name,
                    "city_ward_name": city_ward,
                    "reason": "duplicate",
                }
            )
            continue

        seen_keys.add(dedupe_key)
        valid.append(
            {
                "store_id": store_id,
                "store_name": store_name,
                "city_ward_name": city_ward,
                "business_type": row.get("business_type"),
                "corporate_number": row.get("corporate_number"),
                "store_name_jp": str(row.get("store_name_jp", "")).strip() or None,
                "city_ward_name_jp": str(row.get("city_ward_name_jp", "")).strip() or None,
            }
        )

    return ValidationResult(valid_records=valid, skipped_records=skipped)


def _build_validation_log_records(
    df: pd.DataFrame,
    validation: ValidationResult,
) -> list[dict[str, Any]]:
    skipped_lookup: dict[tuple[str | None, str, str], str] = {}
    for record in validation.skipped_records:
        key = (
            record.get("store_id"),
            str(record.get("store_name", "")).strip(),
            str(record.get("city_ward_name", "")).strip(),
        )
        skipped_lookup[key] = str(record.get("reason", "")).strip() or "skipped"

    rows: list[dict[str, Any]] = []
    for _, raw_row in df.iterrows():
        store_id = str(raw_row.get("store_id", "")).strip() or None
        store_name = str(raw_row.get("store_name", "")).strip()
        city_ward_name = str(raw_row.get("city_ward_name", "")).strip()
        key = (store_id, store_name, city_ward_name)
        reason = skipped_lookup.get(key)
        rows.append(
            {
                "store_id": store_id,
                "store_name": store_name,
                "city_ward_name": city_ward_name,
                "business_type": raw_row.get("business_type"),
                "corporate_number": raw_row.get("corporate_number"),
                "store_name_jp": str(raw_row.get("store_name_jp", "")).strip() or None,
                "city_ward_name_jp": str(raw_row.get("city_ward_name_jp", "")).strip() or None,
                "validation_status": "skipped" if reason else "valid",
                "validation_reason": reason or "",
            }
        )
    return rows


def run_monthly_acquisition(
    input_path: str | None = None,
    pages: int = 1,
    limit_per_query: int = 20,
) -> dict[str, Any]:
    normalized_input_path = (input_path or "").strip()
    if normalized_input_path in {"", "string", "null", "none"}:
        source_path = settings.INPUT_PATH
    else:
        source_path = normalized_input_path
    output_dir = Path(settings.OUTPUT_DIR)
    log_dir = Path(settings.LOG_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    df = _load_store_file(source_path)
    validation = _validate_records(df)

    rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    processing_logs: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()
    requests_made = 0
    store_success_count = 0
    store_no_result_count = 0
    store_error_count = 0

    for record in validation.valid_records:
        base_query = _build_query(
            city_ward_name=record["city_ward_name"],
            store_name=record["store_name"],
            char_limit=settings.QUERY_CHAR_LIMIT,
        )
        query_variants = _build_query_variants(
            city_ward_name=record["city_ward_name"],
            store_name=record["store_name"],
            char_limit=settings.QUERY_CHAR_LIMIT,
            city_ward_name_jp=record.get("city_ward_name_jp"),
            store_name_jp=record.get("store_name_jp"),
        )
        try:
            jobs: list[dict[str, Any]] = []
            used_query = base_query
            attempted_queries: list[str] = []
            for variant in query_variants:
                requests_made += 1
                attempted_queries.append(variant)
                jobs = fetch_jobs_api(
                    limit=max(1, limit_per_query * max(1, pages)),
                    query=variant,
                    location=record["city_ward_name"],
                    retries=settings.MAX_RETRIES,
                )
                if jobs:
                    used_query = variant
                    break

            if not jobs:
                store_no_result_count += 1
                processing_logs.append(
                    {
                        "store_id": record["store_id"],
                        "store_name": record["store_name"],
                        "city_ward_name": record["city_ward_name"],
                        "status": "no_result",
                        "attempted_query_count": len(attempted_queries),
                        "attempted_queries": " | ".join(attempted_queries),
                        "matched_query": None,
                        "jobs_found": 0,
                        "error": "",
                    }
                )
                rows.append(
                    {
                        "store_id": record["store_id"],
                        "store_name": record["store_name"],
                        "query_string": base_query,
                        "fetched_at": now,
                        "has_job_listing": False,
                        "media_name": None,
                        "job_title": None,
                        "job_url": None,
                        "posted_date": None,
                        "status": "no_result",
                    }
                )
                continue

            store_success_count += 1
            processing_logs.append(
                {
                    "store_id": record["store_id"],
                    "store_name": record["store_name"],
                    "city_ward_name": record["city_ward_name"],
                    "status": "success",
                    "attempted_query_count": len(attempted_queries),
                    "attempted_queries": " | ".join(attempted_queries),
                    "matched_query": used_query,
                    "jobs_found": len(jobs),
                    "error": "",
                }
            )
            for job in jobs:
                rows.append(
                    {
                        "store_id": record["store_id"],
                        "store_name": record["store_name"],
                        "query_string": used_query,
                        "fetched_at": now,
                        "has_job_listing": True,
                        "media_name": _normalize_media_name(job.get("url")) or job.get("company"),
                        "job_title": job.get("title"),
                        "job_url": job.get("url"),
                        "posted_date": job.get("posted_date"),
                        "status": "success",
                    }
                )
        except Exception as exc:  # noqa: BLE001
            store_error_count += 1
            errors.append(
                {
                    "store_id": record["store_id"],
                    "store_name": record["store_name"],
                    "city_ward_name": record["city_ward_name"],
                    "error": str(exc),
                }
            )
            processing_logs.append(
                {
                    "store_id": record["store_id"],
                    "store_name": record["store_name"],
                    "city_ward_name": record["city_ward_name"],
                    "status": "error",
                    "attempted_query_count": len(attempted_queries),
                    "attempted_queries": " | ".join(attempted_queries),
                    "matched_query": None,
                    "jobs_found": 0,
                    "error": str(exc),
                }
            )
            rows.append(
                {
                    "store_id": record["store_id"],
                    "store_name": record["store_name"],
                    "query_string": base_query,
                    "fetched_at": now,
                    "has_job_listing": False,
                    "media_name": None,
                    "job_title": None,
                    "job_url": None,
                    "posted_date": None,
                    "status": "error",
                }
            )

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_csv_path = output_dir / f"google_jobs_{stamp}.csv"
    validation_log_path = log_dir / f"validation_{stamp}.csv"
    error_log_path = log_dir / f"errors_{stamp}.csv"
    summary_path = output_dir / f"summary_{stamp}.xlsx"

    result_df = pd.DataFrame(rows)
    validation_log_df = pd.DataFrame(_build_validation_log_records(df, validation))
    error_log_df = pd.DataFrame(processing_logs)
    result_df.to_csv(output_csv_path, index=False, encoding="utf-8-sig")
    validation_log_df.to_csv(validation_log_path, index=False, encoding="utf-8-sig")
    error_log_df.to_csv(error_log_path, index=False, encoding="utf-8-sig")

    media_counter = Counter([v for v in result_df.get("media_name", []).tolist() if v]) if not result_df.empty else Counter()

    summary_df = pd.DataFrame(
        [
            ("total_input_records", len(df)),
            ("valid_records", len(validation.valid_records)),
            ("skipped_records", len(validation.skipped_records)),
            ("success_records", store_success_count),
            ("no_result_records", store_no_result_count),
            ("error_records", store_error_count),
            ("api_requests", requests_made),
        ],
        columns=["metric", "value"],
    )
    media_df = pd.DataFrame(list(media_counter.items()), columns=["media_name", "count"])

    with pd.ExcelWriter(summary_path, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="summary", index=False)
        media_df.to_excel(writer, sheet_name="media_counts", index=False)
        error_log_df.to_excel(writer, sheet_name="errors", index=False)

    success_rate = 0.0
    if validation.valid_records:
        success_rate = round((store_success_count / len(validation.valid_records)) * 100, 2)

    return {
        "input_path": str(source_path),
        "output_csv": str(output_csv_path),
        "summary_excel": str(summary_path),
        "validation_log": str(validation_log_path),
        "error_log": str(error_log_path),
        "total_input_records": len(df),
        "valid_records": len(validation.valid_records),
        "skipped_records": len(validation.skipped_records),
        "success_rate": success_rate,
        "success_records": store_success_count,
        "no_result_records": store_no_result_count,
        "error_records": store_error_count,
        "api_requests": requests_made,
    }
