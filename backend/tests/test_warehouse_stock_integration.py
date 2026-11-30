
from app.models.category import Category
from app.models.products import Product
from app.models.warehouse import Warehouse
from app.models.warehouse_stock import WarehouseStock
from app.models.stock_movement import StockMovement

from tests.conftest import create_test_user, get_auth_headers


def create_inventory_base(db_session):
    """Create a category, product and warehouse for stock tests."""

    category = Category(
        name="Stock Test Category",
        description="Category for stock integration tests"
    )

    warehouse = Warehouse(
        name="Stock Test Warehouse",
        location="Agra"
    )

    db_session.add_all([category, warehouse])
    db_session.flush()

    product = Product(
        name="Stock Test Product",
        price=999,
        sku="STOCK-INT-001",
        category_id=category.id
    )

    db_session.add(product)
    db_session.commit()

    return product, warehouse


def create_stock(db_session, product, warehouse, quantity=10, reorder_level=5):
    """Create an existing warehouse stock record."""

    stock = WarehouseStock(
        product_id=product.id,
        warehouse_id=warehouse.id,
        quantity=quantity,
        reorder_level=reorder_level
    )

    db_session.add(stock)
    db_session.commit()
    db_session.refresh(stock)

    return stock


# 1. GET ALL STOCK WITH FILTERS

def test_get_all_stock_with_filters(client, db_session):
    product, warehouse = create_inventory_base(db_session)

    stock = create_stock(
        db_session,
        product,
        warehouse,
        quantity=20
    )

    user = create_test_user(db_session, "staff")

    response = client.get(
        f"/stock/?warehouse_id={warehouse.id}&product_id={product.id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert len(data) == 1
    assert data[0]["id"] == stock.id
    assert data[0]["product_id"] == product.id
    assert data[0]["warehouse_id"] == warehouse.id
    assert data[0]["quantity"] == 20


# 2. STOCK IN AND DATABASE PERSISTENCE

def test_stock_in_creates_stock_and_movement(client, db_session):
    product, warehouse = create_inventory_base(db_session)

    user = create_test_user(db_session, "staff")

    payload = {
        "product_id": product.id,
        "warehouse_id": warehouse.id,
        "quantity": 15,
        "reorder_level": 5
    }

    response = client.post(
        "/stock/in",
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["product_id"] == product.id
    assert data["warehouse_id"] == warehouse.id
    assert data["quantity"] == 15

    saved_stock = db_session.query(WarehouseStock).filter(
        WarehouseStock.product_id == product.id,
        WarehouseStock.warehouse_id == warehouse.id
    ).first()

    assert saved_stock is not None
    assert saved_stock.quantity == 15
    assert saved_stock.reorder_level == 5

    movement = db_session.query(StockMovement).filter(
        StockMovement.product_id == product.id,
        StockMovement.warehouse_id == warehouse.id,
        StockMovement.movement_type == "STOCK_IN"
    ).first()

    assert movement is not None
    assert movement.quantity == 15


# 3. STOCK OUT AND DATABASE PERSISTENCE

def test_stock_out_updates_stock_and_creates_movement(
    client, db_session
):
    product, warehouse = create_inventory_base(db_session)

    create_stock(
        db_session,
        product,
        warehouse,
        quantity=20
    )

    user = create_test_user(db_session, "staff")

    payload = {
        "product_id": product.id,
        "warehouse_id": warehouse.id,
        "quantity": 7
    }

    response = client.post(
        "/stock/out",
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["quantity"] == 13

    saved_stock = db_session.query(WarehouseStock).filter(
        WarehouseStock.product_id == product.id,
        WarehouseStock.warehouse_id == warehouse.id
    ).first()

    assert saved_stock.quantity == 13

    movement = db_session.query(StockMovement).filter(
        StockMovement.product_id == product.id,
        StockMovement.warehouse_id == warehouse.id,
        StockMovement.movement_type == "STOCK_OUT"
    ).first()

    assert movement is not None
    assert movement.quantity == 7


# 4. TRANSFER STOCK BETWEEN WAREHOUSES

def test_transfer_stock_updates_both_warehouses(
    client, db_session
):
    product, source = create_inventory_base(db_session)

    destination = Warehouse(
        name="Destination Warehouse",
        location="Delhi"
    )

    db_session.add(destination)
    db_session.commit()
    db_session.refresh(destination)

    create_stock(
        db_session,
        product,
        source,
        quantity=20
    )

    user = create_test_user(db_session, "manager")

    payload = {
        "product_id": product.id,
        "source_warehouse_id": source.id,
        "destination_warehouse_id": destination.id,
        "quantity": 8
    }

    response = client.post(
        "/stock/transfer",
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["transferred_quantity"] == 8
    assert data["source_remaining"] == 12
    assert data["destination_total"] == 8

    source_stock = db_session.query(WarehouseStock).filter(
        WarehouseStock.product_id == product.id,
        WarehouseStock.warehouse_id == source.id
    ).first()

    destination_stock = db_session.query(WarehouseStock).filter(
        WarehouseStock.product_id == product.id,
        WarehouseStock.warehouse_id == destination.id
    ).first()

    assert source_stock.quantity == 12
    assert destination_stock.quantity == 8

    movements = db_session.query(StockMovement).filter(
        StockMovement.product_id == product.id
    ).all()

    movement_types = {movement.movement_type for movement in movements}

    assert "TRANSFER_OUT" in movement_types
    assert "TRANSFER_IN" in movement_types


# 5. UPDATE REORDER LEVEL

def test_update_reorder_level_persists_changes(client, db_session):
    product, warehouse = create_inventory_base(db_session)

    create_stock(
        db_session,
        product,
        warehouse,
        quantity=20,
        reorder_level=5
    )

    user = create_test_user(db_session, "manager")

    payload = {
        "reorder_level": 15
    }

    response = client.patch(
        f"/stock/{product.id}/{warehouse.id}/reorder-level",
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["product_id"] == product.id
    assert data["warehouse_id"] == warehouse.id
    assert data["reorder_level"] == 15

    db_session.expire_all()

    saved_stock = db_session.query(WarehouseStock).filter(
        WarehouseStock.product_id == product.id,
        WarehouseStock.warehouse_id == warehouse.id
    ).first()

    assert saved_stock.reorder_level == 15


# 6. GET LOW STOCK

def test_get_low_stock_returns_matching_records(client, db_session):
    product, warehouse = create_inventory_base(db_session)

    create_stock(
        db_session,
        product,
        warehouse,
        quantity=3,
        reorder_level=5
    )

    user = create_test_user(db_session, "staff")

    response = client.get(
        "/stock/low-stock",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert len(data) == 1

    assert data[0]["product_id"] == product.id
    assert data[0]["product_name"] == product.name
    assert data[0]["warehouse_id"] == warehouse.id
    assert data[0]["quantity"] == 3
    assert data[0]["reorder_level"] == 5
    assert data[0]["reorder_quantity"] == 2


# 7. GET STOCK MOVEMENTS WITH FILTERING AND PAGINATION

def test_get_stock_movements_with_filters_and_pagination(
    client, db_session
):
    product, warehouse = create_inventory_base(db_session)

    user = create_test_user(db_session, "staff")

    stock_in_payload = {
        "product_id": product.id,
        "warehouse_id": warehouse.id,
        "quantity": 20,
        "reorder_level": 5
    }

    stock_out_payload = {
        "product_id": product.id,
        "warehouse_id": warehouse.id,
        "quantity": 5
    }

    client.post(
        "/stock/in",
        json=stock_in_payload,
        headers=get_auth_headers(user)
    )

    client.post(
        "/stock/out",
        json=stock_out_payload,
        headers=get_auth_headers(user)
    )

    response = client.get(
        f"/stock/movements?product_id={product.id}"
        f"&warehouse_id={warehouse.id}&skip=0&limit=1",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total_records"] == 2
    assert data["skip"] == 0
    assert data["limit"] == 1
    assert len(data["movements"]) == 1

    movement = data["movements"][0]

    assert movement["product_id"] == product.id
    assert movement["warehouse_id"] == warehouse.id

    # Check movement type filtering.
    filtered_response = client.get(
        f"/stock/movements?product_id={product.id}"
        f"&movement_type=STOCK_IN",
        headers=get_auth_headers(user)
    )

    assert filtered_response.status_code == 200

    filtered_data = filtered_response.json()["data"]

    assert filtered_data["total_records"] == 1
    assert filtered_data["movements"][0]["movement_type"] == "STOCK_IN"


# 8. GET STOCK SUMMARY

def test_get_stock_summary_returns_correct_counts(
    client, db_session
):
    product, warehouse = create_inventory_base(db_session)

    create_stock(
        db_session,
        product,
        warehouse,
        quantity=4,
        reorder_level=5
    )

    user = create_test_user(db_session, "staff")

    response = client.get(
        "/stock/summary",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total_products"] == 1
    assert data["total_units"] == 4
    assert data["low_stock_count"] == 1
    assert data["out_of_stock_count"] == 0
    assert data["active_warehouses"] == 1
