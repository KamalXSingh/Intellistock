import os
import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


from app.models.user import User
from app.core.security import hash_password, create_access_token
from app.database.connection import Base, get_db
from app.main import app


from fastapi.testclient import TestClient

load_dotenv()

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL is not configured")

test_engine = create_engine(TEST_DATABASE_URL)
Base.metadata.create_all(bind=test_engine)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine
)

@pytest.fixture
def db_session():
    connection=test_engine.connect()
    
    transaction=connection.begin()
    
    session=TestingSessionLocal(
        bind=connection,
        join_transaction_mode="create_savepoint"
    )
    
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        
@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session
        
    app.dependency_overrides[get_db]=override_get_db
    
    with TestClient(app) as test_client:
        yield test_client
        
    app.dependency_overrides.clear()
    
    
def create_test_user(db_session, role="staff"):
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