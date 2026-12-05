import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

REDIS_URL=os.getenv("REDIS_URL","redis://localhost:6379/0")

celery_app=Celery(
    "intellistock",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["app.tasks.notifications"]
)

celery_app.autodiscover_tasks(["app.tasks"])

celery_app.conf.beat_schedule={
    "recover-pending-notifications":{
        "task":"app.tasks.notifications.recover_pending_notifications",
        "schedule":300.0
    }
}

celery_app.conf.timezone="UTC"