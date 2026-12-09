from pydantic import BaseModel, Field
from decimal import Decimal
from datetime import date
from pydantic import ConfigDict
from datetime import datetime


class PurchaseOrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    ordered_quantity: int = Field(gt=0)
    unit_price: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )


class PurchaseOrderCreate(BaseModel):
    supplier_id: int = Field(gt=0)
    warehouse_id: int = Field(gt=0)
    expected_delivery_date: date | None = None
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)
    
    
class PurchaseOrderItemResponse(BaseModel):
    id: int
    product_id: int
    ordered_quantity: int
    received_quantity: int
    unit_price: Decimal

    model_config = ConfigDict(from_attributes=True)


class PurchaseOrderSummary(BaseModel):
    id: int
    order_number: str
    supplier_id: int
    warehouse_id: int
    created_by: int
    status: str
    total_amount: Decimal
    expected_delivery_date: date | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PurchaseOrderResponse(PurchaseOrderSummary):
    items: list[PurchaseOrderItemResponse]