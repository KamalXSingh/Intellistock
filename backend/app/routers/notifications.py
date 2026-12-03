from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session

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

@router.post("/{notification_id}/retry")
def retry_notification(
    notification_id:int,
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
        
    if notification.status not in ["FAILED","PENDING"]:
        raise HTTPException(
            status_code=409,
            detail="Only failed and pending notifications can be retried"
        )
        
    warehoue=db.query(Warehouse).filter(
        Warehouse.id==notification.warehouse_id
    ).first()
    
    if not warehoue:
        raise HTTPException(
            status_code=404,
            detail="Warehouse not found"
        )
        
    # Mark it pending before queueing the task
    notification.status="PENDING"
    notification.error_message=None
    db.commit()
    
    try:
        send_low_stock_notification.delay(
            notification.id,
            notification.product_name,
            notification.sku,
            warehoue.name,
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
        "message":"Notification not queued",
        "data":{
            "notification_id":notification.id,
            "status":notification.status
        }
    }