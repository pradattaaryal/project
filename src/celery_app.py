from celery import Celery
from src.services.acquisition_service import run_monthly_acquisition

# Define Celery app with Redis as broker and backend
celery_app = Celery(
    "worker",
    broker="redis://redis:6379/0",
    backend="redis://redis:6379/0"
)


@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def run_acquisition_task(self, input_path=None, pages=1, limit_per_query=20):
    return run_monthly_acquisition(input_path=input_path, pages=pages, limit_per_query=limit_per_query)