
from app.models.products import Product
from app.models.category import Category
from app.models.suppliers import Supplier
from tests.conftest import create_test_user, get_auth_headers


def test_create_product_with_category_and_supplier(client, db_session):
    category = Category(
        name="Integration Electronics",
        description="Integration testing"
    )
    db_session.add(category)
    db_session.flush()

    supplier = Supplier(name="Integration Supplier")
    db_session.add(supplier)
    db_session.commit()

    user = create_test_user(db_session, "manager")

    response = client.post(
        "/products/",
        json={
            "name": "Integration Mouse",
            "price": 1499,
            "sku": "INT-MOUSE-001",
            "category_id": category.id,
            "supplier_id": supplier.id
        },
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["name"] == "Integration Mouse"
    assert data["category"]["name"] == "Integration Electronics"
    assert data["supplier"]["name"] == "Integration Supplier"

    saved_product = db_session.query(Product).filter(
        Product.sku == "INT-MOUSE-001"
    ).first()

    assert saved_product is not None
    assert saved_product.category_id == category.id
    assert saved_product.supplier_id == supplier.id


def test_update_product_persists_changes(client, db_session):
    category = Category(
        name="Update Integration Category",
        description="Testing product updates"
    )
    db_session.add(category)
    db_session.flush()

    product = Product(
        name="Original Mouse",
        price=999,
        sku="UPDATE-INT-001",
        category_id=category.id
    )
    db_session.add(product)
    db_session.commit()

    product_id = product.id

    user = create_test_user(db_session, "manager")

    response = client.patch(
        f"/products/{product_id}",
        json={
            "name": "Updated Mouse",
            "price": 1299
        },
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["name"] == "Updated Mouse"
    assert data["price"] == 1299

    db_session.expire_all()

    updated_product = db_session.query(Product).filter(
        Product.id == product_id
    ).first()

    assert updated_product is not None
    assert updated_product.name == "Updated Mouse"
    assert updated_product.price == 1299
    assert updated_product.sku == "UPDATE-INT-001"


def test_delete_product_removes_database_record(client, db_session):
    category = Category(
        name="Delete Integration Category",
        description="Testing product deletion"
    )
    db_session.add(category)
    db_session.flush()

    product = Product(
        name="Delete Integration Mouse",
        price=999,
        sku="DELETE-INT-001",
        category_id=category.id
    )
    db_session.add(product)
    db_session.commit()

    product_id = product.id

    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/products/{product_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Product deleted successfully"

    db_session.expire_all()

    deleted_product = db_session.query(Product).filter(
        Product.id == product_id
    ).first()

    assert deleted_product is None


def test_product_creation_fails_with_invalid_supplier(client, db_session):
    category = Category(
        name="Invalid Supplier Integration Category",
        description="Testing foreign key validation"
    )
    db_session.add(category)
    db_session.flush()

    user = create_test_user(db_session, "manager")

    response = client.post(
        "/products/",
        json={
            "name": "Invalid Supplier Mouse",
            "price": 999,
            "sku": "INVALID-SUP-INT-001",
            "category_id": category.id,
            "supplier_id": 999999
        },
        headers=get_auth_headers(user)
    )

    assert response.status_code == 409
    assert response.json()["message"] == "Invalid supplier_id"

    saved_product = db_session.query(Product).filter(
        Product.sku == "INVALID-SUP-INT-001"
    ).first()

    assert saved_product is None
