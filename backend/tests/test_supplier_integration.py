
from app.models.suppliers import Supplier
from app.models.products import Product
from app.models.category import Category

from tests.conftest import create_test_user, get_auth_headers


def test_create_supplier_persists_in_database(client, db_session):
    user = create_test_user(db_session, "manager")

    response = client.post(
        "/suppliers/",
        json={"name": "Integration Supplier"},
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Integration Supplier"

    saved_supplier = db_session.query(Supplier).filter(
        Supplier.name == "Integration Supplier"
    ).first()

    assert saved_supplier is not None


def test_supplier_retrieval_includes_associated_products(client, db_session):
    category = Category(
        name="Supplier Integration Category",
        description="Testing supplier relationship"
    )
    db_session.add(category)
    db_session.flush()

    supplier = Supplier(name="Product Linked Supplier")
    db_session.add(supplier)
    db_session.flush()

    product = Product(
        name="Supplier Integration Mouse",
        price=999,
        sku="SUP-INT-001",
        category_id=category.id,
        supplier_id=supplier.id
    )
    db_session.add(product)
    db_session.commit()

    user = create_test_user(db_session, "staff")

    response = client.get(
        f"/suppliers/{supplier.id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["name"] == "Product Linked Supplier"
    assert len(data["products"]) == 1
    assert data["products"][0]["name"] == "Supplier Integration Mouse"


def test_update_supplier_persists_changes(client, db_session):
    supplier = Supplier(name="Original Supplier")
    db_session.add(supplier)
    db_session.commit()

    supplier_id = supplier.id

    user = create_test_user(db_session, "manager")

    response = client.patch(
        f"/suppliers/{supplier_id}",
        json={"name": "Updated Supplier"},
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Updated Supplier"

    db_session.expire_all()

    updated_supplier = db_session.query(Supplier).filter(
        Supplier.id == supplier_id
    ).first()

    assert updated_supplier is not None
    assert updated_supplier.name == "Updated Supplier"


def test_delete_supplier_without_products(client, db_session):
    supplier = Supplier(name="Supplier To Delete")
    db_session.add(supplier)
    db_session.commit()

    supplier_id = supplier.id

    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/suppliers/{supplier_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    db_session.expire_all()

    deleted_supplier = db_session.query(Supplier).filter(
        Supplier.id == supplier_id
    ).first()

    assert deleted_supplier is None


def test_delete_supplier_with_products_fails(client, db_session):
    category = Category(
        name="Supplier Delete Category",
        description="Testing supplier deletion protection"
    )
    db_session.add(category)
    db_session.flush()

    supplier = Supplier(name="Supplier With Products")
    db_session.add(supplier)
    db_session.flush()

    product = Product(
        name="Protected Supplier Product",
        price=999,
        sku="SUP-DELETE-001",
        category_id=category.id,
        supplier_id=supplier.id
    )
    db_session.add(product)
    db_session.commit()

    supplier_id = supplier.id
    product_id = product.id

    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/suppliers/{supplier_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 409

    db_session.expire_all()

    saved_supplier = db_session.query(Supplier).filter(
        Supplier.id == supplier_id
    ).first()

    saved_product = db_session.query(Product).filter(
        Product.id == product_id
    ).first()

    assert saved_supplier is not None
    assert saved_product is not None
