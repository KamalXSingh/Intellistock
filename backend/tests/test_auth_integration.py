from app.models.user import User


#REGISTRATION


def test_user_can_register(client,db_session):
    user_data={
        "name":"Integration User",
        "email":"integration@test.com",
        "password":"TestPassword123"
    }
    
    response=client.post("/auth/register",json=user_data)
    
    response_data=response.json()
    
    assert response_data["success"] is True
    assert response_data["data"]["email"] ==user_data["email"]
    assert response_data["data"]["role"]=="staff"
    
    saved_user =db_session.query(User).filter(
        User.email==user_data["email"]
    ).first()
    
    assert saved_user is not None
    assert saved_user.hashed_password != user_data["password"]
    
def test_duplicated_email_registration_fails(client):
    user_data={
        "name":"Integration User",
        "email":"duplicate@test.com",
        "password":"TestPassword123"
    }
    
    first_response=client.post(
        "/auth/register",
        json=user_data
    )
    
    second_response=client.post(
        "/auth/register",
        json=user_data
    )
    
    assert first_response.status_code==200
    assert second_response.status_code==409
    
    
#LOGIN

def test_registered_user_can_login(client):
    user_data={
        "name":"Login User",
        "email":"login@test.com",
        "password":"TestPassword123"
    }
    
    client.post("/auth/register",json=user_data)
    
    response=client.post(
        "/auth/login",
        json={
            "email":user_data["email"],
            "password":user_data["password"]
        }
    )
    
    assert response.status_code==200
    response_data=response.json()
    
    assert "access_token" in response_data
    assert response_data["token_type"]=="bearer"
    
def test_login_fail_with_wrong_password(client):
    user_data={
        "name":"Wrong Password User",
        "email":"wrong@password.com",
        "password":"wrongpassword"
    }
    
    client.post("/auth/register",json=user_data)
    
    response=client.post("/auth/login",json={
        "email":user_data["email"],
        "password":"password"
    })
    
    assert response.status_code==401
    
def test_login_fails_for_nonexistent_user(client):
    response=client.post("/auth/login",json={
        "email":"email@mail.com",
        "password":"password123"
    })
    
    assert response.status_code ==401
    
    
#COMPLETE AUTHENTICATION WORKFLOW

def test_register_login_and_access_protected_endpoint(client):
    user_data={
        "name":"Workflow User",
        "email":"workflow@mail.com",
        "password":"TestPassword123"
    }    
    
    register_response=client.post("/auth/register",json=user_data)
    
    assert register_response.status_code==200
    
    login_response=client.post("/auth/login",json={
        "email":user_data["email"],
        "password":user_data["password"]
    })
    
    assert login_response.status_code==200
    
    token=login_response.json()["access_token"]
    
    #Acess protected endpoint
    protected_response=client.get(
        "/products/",
        headers={
            "Authorization":f"Bearer {token}"
        }
    )
    
    assert protected_response.status_code==200

# --------------------------------------------------
# INACTIVE ACCOUNT
# --------------------------------------------------

def test_inactive_user_cannot_login(client, db_session):
    user_data = {
        "name": "Inactive User",
        "email": "inactive@test.com",
        "password": "TestPassword123"
    }

    client.post("/auth/register", json=user_data)

    user = db_session.query(User).filter(
        User.email == user_data["email"]
    ).first()

    user.is_active = False
    db_session.commit()

    response = client.post(
        "/auth/login",
        json={
            "email": user_data["email"],
            "password": user_data["password"]
        }
    )

    assert response.status_code == 403



 