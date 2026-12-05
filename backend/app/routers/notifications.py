from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy.orm import Session


from datetime import datetime,timezone
from typing import Literal
from pydantic import BaseModel
from sqlalchemy import desc
from app.database.connection import get_db
from app.models.notification import Notification
from app.models.warehouse import Warehouse
from app.core.dependencies import require_role
from app.tasks.notifications import send_low_stock_notification
import logging

logger = logging.getLogger(__name__)


router=APIRouter(
    prefix="/notification",
    tags=["Notification"]
)

class NotificationResolveRequest(BaseModel):
    status:Literal["SENT","FAILED"]

@router.get("/")
def get_notifications(
    status:str | None=Query(
        default=None,
        pattern="^(PENDING|SENT|FAILED|SENDING)$"
    ),
    db:Session=Depends(get_db),
    limit:int= Query(default=50,ge=1,le=100),
    offset:int =Query(default=0,ge=0),
    current_user=Depends(require_role(["admin","manager"]))
):
    
    query=db.query(Notification)
    
    if status:
        query=query.filter(Notification.status==status)
    
    notifications=(
        query.order_by(desc(Notification.created_at)).limit(limit).offset(offset).all()
    )

    return{
        "success":True,
        "message":"Notification retrived successfully",
        "data":[
            {
                "id":notification.id,
                "product_name":notification.product_name,
                "sku":notification.sku,
                "warehouse_id":notification.warehouse_id,
                "quantity":notification.quantity,
                "reorder_level":notification.reorder_level,
                "status":notification.status,
                "error_message":notification.error_message,
                "created_at":notification.created_at,
                "sent_at":notification.sent_at
            }
            for notification in notifications
        ]
    }


@router.post("/{notification_id}/retry")
def retry_notification(
    notification_id:int,
    db:Session=Depends(get_db),
    current_user=Depends(require_role(["admin","manager"]))
):
    notification=db.query(Notification).filter(
        Notification.id==notification_id
    ).with_for_update().first()
    
    if not notification:
        raise HTTPException(
            status_code=404,
            detail="Notification not found"
        )
        
    if notification.status not in ["FAILED","PENDING"]:
        raise HTTPException(
            status_code=409,
            detail="Only failed and pending notifications can be retried"
        )
        
    warehouse=db.query(Warehouse).filter(
        Warehouse.id==notification.warehouse_id
    ).first()
    
    if not warehouse:
        raise HTTPException(
            status_code=404,
            detail="Warehouse not found"
        )
        
    # Mark it pending before queueing the task
    notification.status="PENDING"
    notification.error_message=None
    notification.last_queued_at=datetime.now(timezone.utc)
    notification.recovery_attempts=0
    db.commit()
    
    try:
        send_low_stock_notification.delay(
            notification.id,
            notification.product_name,
            notification.sku,
            warehouse.name,
            notification.quantity,
            notification.reorder_level
        )
    except Exception:
        logger.exception(
            "Failed to queue notification_id=%s",
            notification.id
        )
        raise HTTPException(
            status_code=503,
            detail="Could not queue notification retry"
        )
        
    return{
        "success":True,
        "message":"Notification retry queued",
        "data":{
            "notification_id":notification.id,
            "status":notification.status
        }
    }
    
    
@router.patch("/{notification_id}/resolve")
def resolve_notification(
    notification_id:int,
    resolution:NotificationResolveRequest,
    db:Session=Depends(get_db),
    current_user=Depends(require_role(["admin","manager"]))
):
    notification=db.query(Notification).filter(
        Notification.id==notification_id
    ).first()
    
    if not notification:
        raise HTTPException(
            status_code=404,
            detail="Notification not found"
        )
        
    if notification.status!='SENDING':
        raise HTTPException(
            status_code=409,
            detail="Only SENDING notification can be resolved"
        )
        
    notification.status= resolution.status
    
    if resolution.status=='SENT':
        notification.sent_at=datetime.now(timezone.utc)
        notification.error_message=None
        
    else:
        notification.error_message=(
            "Manually resolved as failed after delivery review"
        )
    
    db.commit()
    db.refresh(notification)
    
    return{
        "success":True,
        "message":"Notification resolved succesfully",
        "data":{
            "notification_id":notification.id,
            "status":notification.status
        }
    }