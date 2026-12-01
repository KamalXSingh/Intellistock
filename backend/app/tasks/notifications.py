from app.celery_app import celery_app

@celery_app.task
def send_low_stock_notification(
    product_name: str,
    sku: str,
    warehouse_name: str,
    quantity: int,
    reorder_level: int
):
    print(
        f"""
        LOW STOCK ALERT
        -------------------------
        Product: {product_name}
        SKU: {sku}
        Warehouse: {warehouse_name}
        Remaining quantity: {quantity}
        Reorder level: {reorder_level}
        -------------------------
        """
    )

    return {
        "product": product_name,
        "sku": sku,
        "warehouse": warehouse_name,
        "quantity": quantity,
        "reorder_level": reorder_level,
        "status": "notification_processed"
    }