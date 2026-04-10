import os
import socket

from celery import Celery
from src.services.acquisition_service import run_monthly_acquisition

# Define Celery app with Redis as broker and backend
default_redis_host = "redis"
try:
    socket.gethostbyname(default_redis_host)
    default_broker = f"redis://{default_redis_host}:6379/0"
except OSError:
    # Local dev (outside docker-compose network)
    default_broker = "redis://localhost:6379/0"

broker_url = os.getenv("CELERY_BROKER_URL", default_broker)
result_backend = os.getenv("CELERY_RESULT_BACKEND", broker_url)
celery_app = Celery(
    "worker",
    broker=broker_url,
    backend=result_backend,
)


@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def run_acquisition_task(self, input_path=None, pages=1, limit_per_query=20):
    return run_monthly_acquisition(input_path=input_path, pages=pages, limit_per_query=limit_per_query)