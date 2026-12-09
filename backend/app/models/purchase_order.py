from sqlalchemy import (
    Column, Integer, String, ForeignKey,
    Numeric, Date, DateTime, CheckConstraint, func
)
from sqlalchemy.orm import relationship

from app.database.connection import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    __table_args__ = (
        CheckConstraint(
            "total_amount >= 0",
            name="ck_purchase_order_total_amount"
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'APPROVED', 'ORDERED', "
            "'PARTIALLY_RECEIVED', 'RECEIVED', 'CANCELLED')",
            name="ck_purchase_order_status"
        ),
    )

    id = Column(Integer, primary_key=True)

    order_number = Column(String(50), unique=True, nullable=False)

    supplier_id = Column(
        Integer, ForeignKey("suppliers.id"), nullable=False
    )

    warehouse_id = Column(
        Integer, ForeignKey("warehouses.id"), nullable=False
    )

    created_by = Column(
        Integer, ForeignKey("users.id"), nullable=False
    )

    status = Column(
        String(30), nullable=False,
        default="DRAFT", server_default="DRAFT"
    )

    total_amount = Column(
        Numeric(14, 2), nullable=False,
        default=0, server_default="0"
    )

    expected_delivery_date = Column(Date, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    
    supplier=relationship("Supplier")
    warehouse=relationship("Warehouse")
    
    creator=relationship("User")
    
    items=relationship(
        "PurchaseOrderItem",
        back_populates="purchase_order",
        cascade="all,delete-orphan"
    )