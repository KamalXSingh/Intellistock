
import os
import smtplib
import ssl
from datetime import datetime, timezone

from app.database.connection import SessionLocal
from app.models.notification import Notification


from dotenv import load_dotenv
from email.message import EmailMessage

from app.celery_app import celery_app

load_dotenv()


import logging
logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    autoretry_for=(smtplib.SMTPException, OSError),
    retry_kwargs={"max_retries": 3},
    retry_backoff=True
)
def send_low_stock_notification(
    self,
    notification_id: int,
    product_name: str,
    sku: str,
    warehouse_name: str,
    quantity: int,
    reorder_level: int
):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")
    recipient_email = os.getenv("LOW_STOCK_ALERT_EMAIL")

    if not all([
        smtp_host,
        smtp_email,
        smtp_password,
        recipient_email
    ]):
        raise ValueError("SMTP configuration is incomplete.")

    db = SessionLocal()

    try:
        notification = (
            db.query(Notification)
            .filter(Notification.id == notification_id)
            .first()
        )

        if not notification:
            raise ValueError(
                f"Notification {notification_id} not found"
            )

        message = EmailMessage()
        message["Subject"] = f"Low Stock Alert: {product_name}"
        message["From"] = smtp_email
        message["To"] = recipient_email

        message.set_content(f"""
LOW STOCK ALERT

Product: {product_name}
SKU: {sku}
Warehouse: {warehouse_name}
Remaining quantity: {quantity}
Reorder level: {reorder_level}

Please arrange stock replenishment.
""")

        try:
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls(
                    context=ssl.create_default_context()
                )
                server.login(smtp_email, smtp_password)
                server.send_message(message)

        except (smtplib.SMTPException, OSError) as exc:
            notification.error_message = str(exc)
            notification.status = "PENDING"

            if self.request.retries >= self.max_retries:
                notification.status = "FAILED"

            db.commit()
            raise

        notification.status = "SENT"
        notification.sent_at = datetime.now(timezone.utc)
        notification.error_message = None

        db.commit()

        logger.info(
            "Notification email sent: notification_id=%s",
            notification.id
        )

        return {
            "notification_id": notification.id,
            "status": notification.status
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
     
     