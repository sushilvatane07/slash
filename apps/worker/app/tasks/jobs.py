from app.celery_app import celery_app


@celery_app.task(name="slash.jobs.notifications.dispatch", bind=True, max_retries=3)
def dispatch_notification_emails(self) -> dict:
    """Placeholder task entrypoint invoked by Celery Beat/workers when Redis & email are configured."""
    return {"status": "unconfigured", "sent": 0}


@celery_app.task(name="slash.jobs.metrics.collect", bind=True, max_retries=3)
def collect_authorized_metrics(self) -> dict:
    """Scheduled authorized social API metric collection task."""
    return {"status": "unconfigured", "collected": 0}


@celery_app.task(name="slash.jobs.outbox.export", bind=True, max_retries=5)
def export_outbox_to_fabric(self) -> dict:
    """Scheduled PostgreSQL transactional outbox export to Microsoft Fabric OneLake."""
    return {"status": "disabled", "exported": 0}


@celery_app.task(name="slash.jobs.campaigns.deadline_reminders")
def send_deadline_reminders() -> dict:
    """Scheduled campaign deadline reminder dispatcher."""
    return {"status": "unconfigured", "reminded": 0}
