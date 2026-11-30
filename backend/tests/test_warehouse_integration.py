
from app.models.warehouse import Warehouse
from app.models.warehouse_stock import WarehouseStock
from app.models.products import Product
from app.models.category import Category

from tests.conftest import create_test_user, get_auth_headers


def test_create_warehouse_persists_in_database(client, db_session):
    user = create_test_user(db_session, "manager")

    payload = {
        "name": "Integration Warehouse",
        "location": "Agra"
    }

    response = client.post(
        "/warehouses/",
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 201

    data = response.json()["data"]
    assert data["name"] == "Integration Warehouse"
    assert data["location"] == "Agra"
    assert data["is_active"] is True

    saved_warehouse = db_session.query(Warehouse).filter(
        Warehouse.id == data["id"]
    ).first()

    assert saved_warehouse is not None
    assert saved_warehouse.name == "Integration Warehouse"


def test_get_warehouse_by_id(client, db_session):
    warehouse = Warehouse(
        name="Get Warehouse Test",
        location="Delhi"
    )
    db_session.add(warehouse)
    db_session.commit()
    db_session.refresh(warehouse)

    warehouse_id = warehouse.id
    user = create_test_user(db_session, "staff")

    response = client.get(
        f"/warehouses/{warehouse_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]
    assert data["id"] == warehouse_id
    assert data["name"] == "Get Warehouse Test"
    assert data["location"] == "Delhi"


def test_update_warehouse_persists_changes(client, db_session):
    warehouse = Warehouse(
        name="Old Warehouse Name",
        location="Agra"
    )
    db_session.add(warehouse)
    db_session.commit()
    db_session.refresh(warehouse)

    warehouse_id = warehouse.id
    user = create_test_user(db_session, "manager")

    payload = {
        "name": "Updated Warehouse Name",
        "location": "Mumbai"
    }

    response = client.patch(
        f"/warehouses/{warehouse_id}",
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]
    assert data["name"] == "Updated Warehouse Name"
    assert data["location"] == "Mumbai"

    db_session.expire_all()

    updated_warehouse = db_session.query(Warehouse).filter(
        Warehouse.id == warehouse_id
    ).first()

    assert updated_warehouse.name == "Updated Warehouse Name"
    assert updated_warehouse.location == "Mumbai"


def test_delete_warehouse_without_stock(client, db_session):
    warehouse = Warehouse(
        name="Warehouse Without Stock",
        location="Agra"
    )
    db_session.add(warehouse)
    db_session.commit()
    db_session.refresh(warehouse)

    warehouse_id = warehouse.id
    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/warehouses/{warehouse_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 202
    assert response.json()["success"] is True

    deleted_warehouse = db_session.query(Warehouse).filter(
        Warehouse.id == warehouse_id
    ).first()

    assert deleted_warehouse is None


def test_delete_warehouse_with_stock_returns_conflict(
    client, db_session
):
    warehouse = Warehouse(
        name="Warehouse With Stock",
        location="Agra"
    )
    category = Category(
    name="Warehouse Test Category",
    description="Testing warehouse stock"
)

    db_session.add_all([warehouse, category])
    db_session.flush()
    product = Product(
    name="Warehouse Integration Product",
    price=999,
    sku="WH-INT-001",
    category_id=category.id
)

    db_session.add(product)
    db_session.flush()

    stock = WarehouseStock(
        product_id=product.id,
        warehouse_id=warehouse.id,
        quantity=10,
        reorder_level=5
    )

    db_session.add(stock)
    db_session.commit()

    warehouse_id = warehouse.id
    stock_id = stock.id

    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/warehouses/{warehouse_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 409
    assert response.json()["success"] is False
    assert response.json()["message"] == (
    "Cannot delete warehouse because it has stock records"
)

    # Verify neither record was deleted.
    saved_warehouse = db_session.query(Warehouse).filter(
        Warehouse.id == warehouse_id
    ).first()

    saved_stock = db_session.query(WarehouseStock).filter(
        WarehouseStock.id == stock_id
    ).first()

    assert saved_warehouse is not None
    assert saved_stock is not None
