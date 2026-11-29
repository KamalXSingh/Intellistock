
import pytest

from app.models.user import User
from app.core.security import hash_password, create_access_token


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def create_test_user(db_session, role):
    user = User(
        name=f"Test {role}",
        email=f"{role}@test.com",
        hashed_password=hash_password("TestPassword123"),
        role=role,
        is_active=True
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


def get_auth_headers(user):
    token = create_access_token({
        "sub": str(user.id),
        "role": user.role
    })

    return {"Authorization": f"Bearer {token}"}


# --------------------------------------------------
# BASIC AUTHENTICATION TESTS
# --------------------------------------------------

def test_admin_can_access_products(client, db_session):
    admin = create_test_user(db_session, "admin")

    response = client.get(
        "/products/",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200


def test_unauthenticated_user_cannot_access_protected_endpoint(client):
    response = client.get("/products/")

    assert response.status_code == 401


def test_invalid_token_returns_401(client):
    headers = {
        "Authorization": "Bearer invalid.token.value"
    }

    response = client.get(
        "/products/",
        headers=headers
    )

    assert response.status_code == 401


def test_inactive_user_cannot_access_protected_endpoint(
    client, db_session
):
    user = create_test_user(db_session, "staff")

    user.is_active = False
    db_session.commit()

    response = client.get(
        "/products/",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 403


# --------------------------------------------------
# ADMIN-ONLY DELETE OPERATIONS
# --------------------------------------------------

ADMIN_ONLY_DELETE_ENDPOINTS = [
    "/products/1",
    "/suppliers/1",
    "/warehouses/1",
    "/categories/1"
]


@pytest.mark.parametrize("endpoint", ADMIN_ONLY_DELETE_ENDPOINTS)
@pytest.mark.parametrize("role", ["manager", "staff"])
def test_non_admin_cannot_access_admin_only_delete(
    client, db_session, endpoint, role
):
    user = create_test_user(db_session, role)

    response = client.delete(
        endpoint,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 403


@pytest.mark.parametrize("endpoint", ADMIN_ONLY_DELETE_ENDPOINTS)
def test_admin_passes_authorization_for_delete(
    client, db_session, endpoint
):
    admin = create_test_user(db_session, "admin")

    response = client.delete(
        endpoint,
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 404


# --------------------------------------------------
# READ ACCESS - ALL THREE ROLES
# --------------------------------------------------

READ_ENDPOINTS = [
    "/products/",
    "/suppliers/",
    "/warehouses/",
    "/categories/",
    "/stock/",
    "/stock/low-stock",
    "/stock/movements",
    "/stock/summary"
]


@pytest.mark.parametrize("endpoint", READ_ENDPOINTS)
@pytest.mark.parametrize("role", ["admin", "manager", "staff"])
def test_all_roles_can_access_read_endpoints(
    client, db_session, endpoint, role
):
    user = create_test_user(db_session, role)

    response = client.get(
        endpoint,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 200


# --------------------------------------------------
# CREATE OPERATIONS - ADMIN AND MANAGER ONLY
# --------------------------------------------------

CREATE_ENDPOINTS = [
    (
        "/products/",
        {
            "name": "RBAC Test Product",
            "category_id": 999999,
            "supplier_id": None,
            "price": 999,
            "sku": "RBAC-TEST-001",
            "description": "RBAC test",
            "is_active": True
        },
        409
    ),
    (
        "/suppliers/",
        {
            "name": "RBAC Test Supplier"
        },
        200
    ),
    (
        "/warehouses/",
        {
            "name": "RBAC Test Warehouse",
            "location": "Test Location"
        },
        201
    ),
    (
        "/categories/",
        {
            "name": "RBAC Test Category",
            "description": "RBAC test"
        },
        200
    )
]


@pytest.mark.parametrize(
    "endpoint,payload,expected_status",
    CREATE_ENDPOINTS
)
@pytest.mark.parametrize("role", ["admin", "manager"])
def test_admin_and_manager_can_access_create_endpoints(
    client, db_session, endpoint, payload, expected_status, role
):
    user = create_test_user(db_session, role)

    response = client.post(
        endpoint,
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == expected_status


@pytest.mark.parametrize(
    "endpoint,payload,expected_status",
    CREATE_ENDPOINTS
)
def test_staff_cannot_access_create_endpoints(
    client, db_session, endpoint, payload, expected_status
):
    staff = create_test_user(db_session, "staff")

    response = client.post(
        endpoint,
        json=payload,
        headers=get_auth_headers(staff)
    )

    assert response.status_code == 403


# --------------------------------------------------
# UPDATE OPERATIONS - ADMIN AND MANAGER ONLY
# --------------------------------------------------

UPDATE_ENDPOINTS = [
    (
        "PATCH",
        "/products/999999",
        {"name": "Updated Product"}
    ),
    (
        "PUT",
        "/products/999999",
        {
            "name": "Replaced Product",
            "category_id": 999999,
            "supplier_id": None,
            "price": 1000,
            "sku": "REPLACE-001",
            "description": "Replacement test",
            "is_active": True
        }
    ),
    (
        "PATCH",
        "/suppliers/999999",
        {"name": "Updated Supplier"}
    ),
    (
        "PATCH",
        "/warehouses/999999",
        {
            "name": "Updated Warehouse",
            "location": "Updated Location"
        }
    ),
    (
        "PATCH",
        "/categories/999999",
        {"name": "Updated Category"}
    )
]


@pytest.mark.parametrize(
    "method,endpoint,payload",
    UPDATE_ENDPOINTS
)
@pytest.mark.parametrize("role", ["admin", "manager"])
def test_admin_and_manager_can_access_update_endpoints(
    client, db_session, method, endpoint, payload, role
):
    user = create_test_user(db_session, role)

    response = client.request(
        method,
        endpoint,
        json=payload,
        headers=get_auth_headers(user)
    )

    # Nonexistent ID should return 404 after authorization.
    assert response.status_code == 404


@pytest.mark.parametrize(
    "method,endpoint,payload",
    UPDATE_ENDPOINTS
)
def test_staff_cannot_access_update_endpoints(
    client, db_session, method, endpoint, payload
):
    staff = create_test_user(db_session, "staff")

    response = client.request(
        method,
        endpoint,
        json=payload,
        headers=get_auth_headers(staff)
    )

    assert response.status_code == 403


# --------------------------------------------------
# STOCK IN / STOCK OUT - ALL THREE ROLES
# --------------------------------------------------

STOCK_IN_DATA = {
    "product_id": 999999,
    "warehouse_id": 999999,
    "quantity": 10,
    "reorder_level": 5
}

STOCK_OUT_DATA = {
    "product_id": 999999,
    "warehouse_id": 999999,
    "quantity": 5
}


@pytest.mark.parametrize(
    "endpoint,payload",
    [
        ("/stock/in", STOCK_IN_DATA),
        ("/stock/out", STOCK_OUT_DATA)
    ]
)
@pytest.mark.parametrize("role", ["admin", "manager", "staff"])
def test_all_roles_can_access_stock_in_and_out(
    client, db_session, endpoint, payload, role
):
    user = create_test_user(db_session, role)

    response = client.post(
        endpoint,
        json=payload,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 404


# --------------------------------------------------
# STOCK TRANSFER - ADMIN AND MANAGER ONLY
# --------------------------------------------------

TRANSFER_DATA = {
    "product_id": 999999,
    "source_warehouse_id": 999999,
    "destination_warehouse_id": 999998,
    "quantity": 5
}


@pytest.mark.parametrize("role", ["admin", "manager"])
def test_admin_and_manager_can_access_stock_transfer(
    client, db_session, role
):
    user = create_test_user(db_session, role)

    response = client.post(
        "/stock/transfer",
        json=TRANSFER_DATA,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 404


def test_staff_cannot_transfer_stock(client, db_session):
    staff = create_test_user(db_session, "staff")

    response = client.post(
        "/stock/transfer",
        json=TRANSFER_DATA,
        headers=get_auth_headers(staff)
    )

    assert response.status_code == 403


# --------------------------------------------------
# REORDER LEVEL - ADMIN AND MANAGER ONLY
# --------------------------------------------------

REORDER_DATA = {
    "reorder_level": 20
}


@pytest.mark.parametrize("role", ["admin", "manager"])
def test_admin_and_manager_can_update_reorder_level(
    client, db_session, role
):
    user = create_test_user(db_session, role)

    response = client.patch(
        "/stock/999999/999999/reorder-level",
        json=REORDER_DATA,
        headers=get_auth_headers(user)
    )

    assert response.status_code == 404


def test_staff_cannot_update_reorder_level(client, db_session):
    staff = create_test_user(db_session, "staff")

    response = client.patch(
        "/stock/999999/999999/reorder-level",
        json=REORDER_DATA,
        headers=get_auth_headers(staff)
    )

    assert response.status_code == 403
