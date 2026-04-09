from fastapi import APIRouter, HTTPException

from src.models.acquisition import AcquisitionRunRequest, AcquisitionRunResponse
from src.services.acquisition_service import run_monthly_acquisition

router = APIRouter(prefix="/acquisition", tags=["Acquisition"])


@router.post("/run", response_model=AcquisitionRunResponse)
def run_acquisition(payload: AcquisitionRunRequest) -> AcquisitionRunResponse:
    try:
        result = run_monthly_acquisition(
            input_path=payload.input_path,
            pages=payload.pages,
            limit_per_query=payload.limit_per_query,
        )
        return AcquisitionRunResponse(**result)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Acquisition failed: {exc}")
