from datetime import UTC, datetime

from app.celery_app import celery_app


@celery_app.task(name="slash.worker.ping")
def ping() -> dict[str, str]:
    return {"status": "ok", "timestamp": datetime.now(UTC).isoformat()}
