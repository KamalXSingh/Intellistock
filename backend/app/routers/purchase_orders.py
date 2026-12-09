from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from uuid import uuid4
from decimal import Decimal

from app.database.connection import get_db
from app.core.dependencies import require_role

from fastapi import Query
from sqlalchemy.orm import selectinload

from app.schemas.purchase_order import (
    PurchaseOrderSummary,
    PurchaseOrderResponse
)

from app.models.purchase_order import PurchaseOrder
from app.models.purchase_order_items import PurchaseOrderItem
from app.models.products import Product
from app.models.suppliers import Supplier
from app.models.warehouse import Warehouse

from app.schemas.purchase_order import PurchaseOrderCreate


router = APIRouter(
    prefix="/purchase-orders",
    tags=["Purchase Orders"]
)


@router.post("/", status_code=201)
def create_purchase_order(
    order_data: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "manager"]))
):
    supplier = db.query(Supplier).filter(
        Supplier.id == order_data.supplier_id
    ).first()

    if not supplier:
        raise HTTPException(
            status_code=404,
            detail="Supplier not found"
        )

    warehouse = db.query(Warehouse).filter(
        Warehouse.id == order_data.warehouse_id,
        Warehouse.is_active == True
    ).first()

    if not warehouse:
        raise HTTPException(
            status_code=404,
            detail="Active warehouse not found"
        )

    product_ids = [
        item.product_id for item in order_data.items
    ]

    if len(product_ids) != len(set(product_ids)):
        raise HTTPException(
            status_code=400,
            detail="Duplicate products in purchase order"
        )

    products = db.query(Product).filter(
        Product.id.in_(product_ids),
        Product.is_active == True
    ).all()

    if len(products) != len(product_ids):
        raise HTTPException(
            status_code=404,
            detail="One or more active products not found"
        )

    total_amount = sum(
        (
            item.ordered_quantity * item.unit_price
            for item in order_data.items
        ),
        Decimal("0.00")
    )

    if total_amount > Decimal("999999999999.99"):
        raise HTTPException(
            status_code=400,
            detail="Purchase order total exceeds allowed limit"
        )

    purchase_order = PurchaseOrder(
        order_number=f"PO-{uuid4().hex.upper()}",
        supplier_id=order_data.supplier_id,
        warehouse_id=order_data.warehouse_id,
        created_by=current_user.id,
        expected_delivery_date=order_data.expected_delivery_date,
        total_amount=total_amount
    )

    for item in order_data.items:
        purchase_order.items.append(
            PurchaseOrderItem(
                product_id=item.product_id,
                ordered_quantity=item.ordered_quantity,
                unit_price=item.unit_price
            )
        )

    db.add(purchase_order)

    try:
        db.commit()
        db.refresh(purchase_order)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Purchase order could not be created"
        )

    return {
        "success": True,
        "message": "Purchase order created successfully",
        "data": {
            "id": purchase_order.id,
            "order_number": purchase_order.order_number,
            "status": purchase_order.status,
            "total_amount": str(purchase_order.total_amount)
        }
    }
    

# GET all purchase orders
@router.get("/")
def get_purchase_orders(
    status: str | None = None,
    supplier_id: int | None = Query(default=None, gt=0),
    warehouse_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(
        require_role(["admin", "manager", "staff"])
    )
):
    query = db.query(PurchaseOrder)

    if status is not None:
        query = query.filter(PurchaseOrder.status == status)

    if supplier_id is not None:
        query = query.filter(
            PurchaseOrder.supplier_id == supplier_id
        )

    if warehouse_id is not None:
        query = query.filter(
            PurchaseOrder.warehouse_id == warehouse_id
        )

    total = query.count()

    orders = (
        query.order_by(
            PurchaseOrder.created_at.desc(),
            PurchaseOrder.id.desc()
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "message": "Purchase orders retrieved successfully",
        "total": total,
        "skip": skip,
        "limit": limit,
        "data": [
            PurchaseOrderSummary.model_validate(order)
            for order in orders
        ]
    }


# GET purchase order by ID
@router.get("/{order_id}")
def get_purchase_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_role(["admin", "manager", "staff"])
    )
):
    order = (
        db.query(PurchaseOrder)
        .options(selectinload(PurchaseOrder.items))
        .filter(PurchaseOrder.id == order_id)
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Purchase order not found"
        )

    return {
        "success": True,
        "message": "Purchase order retrieved successfully",
        "data": PurchaseOrderResponse.model_validate(order)
    }


# Shared status transition helper
def transition_purchase_order(
    order_id: int,
    allowed_statuses: list[str],
    new_status: str,
    db: Session
):
    order = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Purchase order not found"
        )

    if order.status not in allowed_statuses:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot change purchase order status "
                f"from {order.status} to {new_status}"
            )
        )

    order.status = new_status

    try:
        db.commit()
        db.refresh(order)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Purchase order status update failed"
        )

    return {
        "success": True,
        "message": f"Purchase order marked as {new_status}",
        "data": PurchaseOrderSummary.model_validate(order)
    }


# Approve purchase order
@router.patch("/{order_id}/approve")
def approve_purchase_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_role(["admin", "manager"])
    )
):
    return transition_purchase_order(
        order_id=order_id,
        allowed_statuses=["DRAFT"],
        new_status="APPROVED",
        db=db
    )


# Mark purchase order as placed
@router.patch("/{order_id}/order")
def place_purchase_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_role(["admin", "manager"])
    )
):
    return transition_purchase_order(
        order_id=order_id,
        allowed_statuses=["APPROVED"],
        new_status="ORDERED",
        db=db
    )


# Cancel purchase order
@router.patch("/{order_id}/cancel")
def cancel_purchase_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_role(["admin", "manager"])
    )
):
    return transition_purchase_order(
        order_id=order_id,
        allowed_statuses=[
            "DRAFT",
            "APPROVED",
            "ORDERED"
        ],
        new_status="CANCELLED",
        db=db
    )
