## Job Scraper (SerpAPI + Google Jobs)

**Overview**

Simple Python project that fetches Google Jobs listings using SerpAPI and exposes API/batch endpoints for integration workflows.

### 1. Project Structure

- **Root**
  - `requirements.txt`
  - `.env`
  - `README.md`
- **src/**
  - `main.py`
  - `routers/health.py`
  - `routers/jobs.py`
  - `models/job.py`
  - `config/settings.py`
  - `services/job_service.py`

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Environment Variables (`.env`)

```bash
SERPAPI_KEY=your_serpapi_key
SERPAPI_URL=https://serpapi.com/search.json

DEFAULT_QUERY=software engineer
DEFAULT_LOCATION=Kathmandu
```

### 4. Run the API (FastAPI)

```bash
uvicorn src.main:app --reload
```

If `uvicorn` command is not found on Windows:

```bash
python -m uvicorn src.main:app --reload
```

### 5. OpenAPI Documentation

```bash
http://127.0.0.1:8000/docs
```

OpenAPI JSON schema:

```bash
http://127.0.0.1:8000/openapi.json
```

Example API call:

```bash
http://127.0.0.1:8000/jobs?query=backend%20developer&location=Kathmandu&limit=10
```

### 6. Routes and Models

- `health` router:
  - `GET /`
- `jobs` router:
  - `GET /jobs?query=...&location=...&limit=...`
- Pydantic models:
  - `JobItem`
  - `JobListResponse`

### 7. Notes

- This project is configured to use SerpAPI for Google Jobs retrieval.

### 8. Batch Data Acquisition Flow

This project now includes batch acquisition based on a store list file.

- Input: CSV/Excel with required columns:
  - `store_name`
  - `city_ward_name`
- Optional columns:
  - `store_id`
  - `business_type`
  - `corporate_number`
  - `store_name_jp` (recommended for Japan data quality)
  - `city_ward_name_jp` (recommended for Japan data quality)
- Sample file:
  - `data/input/stores_sample.csv`

Run with API endpoint:

```bash
POST /acquisition/run
```

Example payload:

```json
{
  "input_path": "data/input/stores_sample.csv",
  "pages": 1,
  "limit_per_query": 20
}
```

Outputs:

- `data/output/google_jobs_<timestamp>.csv` (UTF-8 BOM)
- `data/output/summary_<timestamp>.xlsx`
- `data/logs/validation_<timestamp>.csv`
- `data/logs/errors_<timestamp>.csv`

