from app.celery_app import celery_app

@celery_app.task
def send_low_stock_notification(product_name:str,quantity:int):
    print(
        f"LOW STOCK ALERT:{product_name} has only {quantity} units remaining"
    )
    return{
        "product":product_name,
        "quantity":quantity,
        "status":"notification processed"
    }