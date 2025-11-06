"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "wallet_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.transaction_tasks"],
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
)

# Configure periodic tasks (Celery Beat)
celery_app.conf.beat_schedule = {
    "process-scheduled-transactions": {
        "task": "app.tasks.transaction_tasks.process_scheduled_transactions",
        "schedule": crontab(minute="*/5"),  # Run every 5 minutes
    },
}

if __name__ == "__main__":
    celery_app.start()
