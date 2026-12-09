from sqlalchemy import (
    Column, Integer, ForeignKey, Numeric,
    CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.database.connection import Base


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    __table_args__ = (
        CheckConstraint(
            "ordered_quantity > 0",
            name="ck_po_item_ordered_quantity"
        ),
        CheckConstraint(
            "received_quantity >= 0",
            name="ck_po_item_received_quantity"
        ),
        CheckConstraint(
            "received_quantity <= ordered_quantity",
            name="ck_po_item_received_limit"
        ),
        CheckConstraint(
            "unit_price > 0",
            name="ck_po_item_unit_price"
        ),
        UniqueConstraint(
            "purchase_order_id", "product_id",
            name="uq_purchase_order_product"
        ),
    )

    id = Column(Integer, primary_key=True)

    purchase_order_id = Column(
        Integer,
        ForeignKey("purchase_orders.id"),
        nullable=False
    )

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False
    )

    ordered_quantity = Column(Integer, nullable=False)

    received_quantity = Column(
        Integer, nullable=False,
        default=0, server_default="0"
    )

    unit_price = Column(Numeric(12, 2), nullable=False)
    
    purchase_order=relationship(
        "PurchaseOrder",
        back_populates="items"
    )
    
    product=relationship("Product")