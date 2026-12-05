import time
import os
import smtplib
import ssl
from datetime import datetime, timezone, timedelta

from sqlalchemy import or_, and_
from app.database.connection import SessionLocal
from app.models.notification import Notification
from app.models.warehouse import Warehouse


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
            .filter(Notification.id == notification_id).with_for_update()
            .first()
        )

        if not notification:
            raise ValueError(
                f"Notification {notification_id} not found"
            )
        
        if notification.status!='PENDING':
            logger.info(
                "Skipping notification_id=%s, status=%s",
                notification_id,notification.status
            )
            
            return{
                "notification_id":notification_id,
                "status":notification.status,
                "message":"Notification skipped"
            }
            
        notification.status="SENDING"
        notification.error_message=None
        db.commit()    
        # time.sleep(10) #Temporary: Lets you observe SENDING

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

        submission_started=False
        try:
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls(
                    context=ssl.create_default_context()
                )
                server.login(smtp_email, smtp_password)
                
                #From this point,the delivery outcome may become uncertain
                submission_started=True
                server.send_message(message)

        except (smtplib.SMTPException, OSError) as exc:
            notification.error_message = str(exc)
            
            if submission_started:
                #Gmail may have accepted the email
                #Keep sending and do not automatically resent.
                notification.status="SENDING"
                db.commit()
                
                logger.warning(
                    "Email outcome uncertain,notification_id=%s",
                    notification_id
                )
                
                return{
                    "notification_id":notification_id,
                    "status":"SENDING",
                    "message":"Delivery outcome uncertain; manual review required "
                }
                
                
            
            notification.status = "PENDING"

            if self.request.retries >= self.max_retries:
                notification.status = "FAILED"
            else:
                notification.last_queued_at=datetime.now(timezone.utc)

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
     
     
@celery_app.task()
def recover_pending_notifications():
    db=SessionLocal()
    
    try:
        cutoff_time=datetime.now(timezone.utc)-timedelta(minutes=10)
        
        exhausted_notifications=(
            db.query(Notification).filter(
                Notification.status=='PENDING',
                Notification.recovery_attempts>=3,
                Notification.last_queued_at<cutoff_time
            ).with_for_update(skip_locked=True).limit(50).all()
        )
        
        for notification in exhausted_notifications:
            notification.status="FAILED"
            notification.error_message="Scheduled recovery limit exhausted"
            
        db.commit()
        if exhausted_notifications:
            logger.info(
        "Marked %s notifications as FAILED due to exhausted recovery attempts",
        len(exhausted_notifications)
    )
        
        notifications=(
            db.query(Notification).filter(
                Notification.status=='PENDING',
                Notification.recovery_attempts<3,
                or_(
                    Notification.last_queued_at<cutoff_time,
                    and_(
                        Notification.last_queued_at.is_(None),
                        Notification.created_at < cutoff_time
                    )
                )
            ).with_for_update(skip_locked=True).limit(50).all()
        )   
        
        logger.info(
            "Found %s notifications eligible for recovery",
            len(notifications)
        )
        
        notification_ids=[]
        
        for notification in notifications:
            notification.recovery_attempts+=1
            notification.last_queued_at = datetime.now(timezone.utc)
            
            notification_ids.append(notification.id)
            
        db.commit()
        
        for notification_id in notification_ids:
            notification=db.query(Notification).filter(
                Notification.id==notification_id
            ).first()
            
            if not notification or notification.status!='PENDING':
                continue
            
            warehouse=db.query(Warehouse).filter(
                Warehouse.id==notification.warehouse_id
            ).first()
            
            if not warehouse:
                logger.warning(
                    "Warehouse not found for notification id %s",
                    notification_id
                )
                continue
            
            try:
                send_low_stock_notification.delay(
                    notification.id,
                    notification.product_name,
                    notification.sku,
                    warehouse.name,
                    notification.quantity,
                    notification.reorder_level
                )
                
                logger.info(
                    "Notification recovery queued: notification_id=%s",
                    notification_id
                )
                
            except Exception:
                db.rollback()
                logger.exception(
                    "Failed to queue recovery: notification_id=%s",
                    notification_id
                )
                raise
        
    finally:
        db.close()
     