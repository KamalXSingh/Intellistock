
from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    DateTime,
    Text,
    CheckConstraint,
    func
)

from app.database.connection import Base



class Notification(Base):
    __tablename__ = "notifications"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'SENT', 'FAILED','SENDING')",
            name="ck_notification_status"
        ),
    )

    id = Column(Integer, primary_key=True)

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False
    )

    warehouse_id = Column(
        Integer,
        ForeignKey("warehouses.id"),
        nullable=False
    )

    product_name = Column(String, nullable=False)
    sku = Column(String, nullable=False)

    quantity = Column(Integer, nullable=False)
    reorder_level = Column(Integer, nullable=False)

    recipient_email = Column(String, nullable=False)

    status = Column(
        String,
        nullable=False,
        default="PENDING"
    )

    error_message = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    sent_at = Column(DateTime(timezone=True), nullable=True)
    
    last_queued_at = Column(
        DateTime(timezone=True),
        nullable=True
    )
    recovery_attempts=Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0"
    )
