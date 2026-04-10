from fastapi import APIRouter, HTTPException

from src.celery_app import run_acquisition_task
from src.models.acquisition import AcquisitionEnqueueResponse, AcquisitionRunRequest

router = APIRouter(prefix="/acquisition", tags=["Acquisition"])


@router.post("/run", response_model=AcquisitionEnqueueResponse)
def run_acquisition(payload: AcquisitionRunRequest) -> AcquisitionEnqueueResponse:
    try:
        async_result = run_acquisition_task.delay(
            input_path=payload.input_path,
            pages=payload.pages,
            limit_per_query=payload.limit_per_query,
        )
        return AcquisitionEnqueueResponse(task_id=async_result.id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Acquisition failed: {exc}")
