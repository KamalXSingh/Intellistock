
from app.models.category import Category
from app.models.products import Product

from tests.conftest import create_test_user, get_auth_headers


def test_create_category_persists_in_database(client, db_session):
    user = create_test_user(db_session, "manager")

    response = client.post(
        "/categories/",
        json={
            "name": "Integration Category",
            "description": "Testing category integration"
        },
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Integration Category"

    saved_category = db_session.query(Category).filter(
        Category.name == "Integration Category"
    ).first()

    assert saved_category is not None


def test_get_category_with_associated_products(client, db_session):
    category = Category(
        name="Category With Products",
        description="Testing category relationship"
    )
    db_session.add(category)
    db_session.flush()

    product = Product(
        name="Category Integration Mouse",
        price=999,
        sku="CAT-INT-001",
        category_id=category.id
    )
    db_session.add(product)
    db_session.commit()

    category_id = category.id

    user = create_test_user(db_session, "staff")

    response = client.get(
        f"/categories/{category_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["name"] == "Category With Products"

    # Verify the relationship through the database
    saved_product = db_session.query(Product).filter(
        Product.category_id == category_id
    ).first()

    assert saved_product is not None
    assert saved_product.name == "Category Integration Mouse"

def test_update_category_persists_changes(client, db_session):
    category = Category(
        name="Original Category",
        description="Original description"
    )
    db_session.add(category)
    db_session.commit()

    category_id = category.id
    user = create_test_user(db_session, "manager")

    response = client.patch(
        f"/categories/{category_id}",
        json={"name": "Updated Category"},
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Updated Category"

    db_session.expire_all()

    updated_category = db_session.query(Category).filter(
        Category.id == category_id
    ).first()

    assert updated_category is not None
    assert updated_category.name == "Updated Category"
    assert updated_category.description == "Original description"


def test_delete_category_without_products(client, db_session):
    category = Category(
        name="Category To Delete",
        description="Testing deletion"
    )
    db_session.add(category)
    db_session.commit()

    category_id = category.id
    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/categories/{category_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200

    db_session.expire_all()

    deleted_category = db_session.query(Category).filter(
        Category.id == category_id
    ).first()

    assert deleted_category is None


def test_delete_category_with_products_fails(client, db_session):
    category = Category(
        name="Protected Category",
        description="Testing deletion protection"
    )
    db_session.add(category)
    db_session.flush()

    product = Product(
        name="Protected Category Mouse",
        price=999,
        sku="CAT-DELETE-001",
        category_id=category.id
    )
    db_session.add(product)
    db_session.commit()

    category_id = category.id
    product_id = product.id

    user = create_test_user(db_session, "admin")

    response = client.delete(
        f"/categories/{category_id}",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 409

    db_session.expire_all()

    saved_category = db_session.query(Category).filter(
        Category.id == category_id
    ).first()

    saved_product = db_session.query(Product).filter(
        Product.id == product_id
    ).first()

    assert saved_category is not None
    assert saved_product is not None
