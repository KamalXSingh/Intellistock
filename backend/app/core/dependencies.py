from fastapi import Depends,HTTPException
from fastapi.security import OAuth2PasswordBearer,HTTPBearer,HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

import jwt
from jwt.exceptions import InvalidTokenError

from app.database.connection import get_db
from app.models.user import User
from app.core.security import SECRET_KEY,ALGORITHM

bearer_scheme = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db:Session=Depends(get_db)
):
    token = credentials.credentials
    credentials_exception=HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authentication":"Bearer"}
    )
    
    try:
        payload=jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        
        user_id=payload.get("sub")
        
        if user_id is None:
            raise credentials_exception
        
    except InvalidTokenError:
        raise credentials_exception

    user=db.query(User).filter(
        User.id==int(user_id)
    ).first()
    
    if not isinstance(user_id, str) or not user_id.isdigit():
        raise credentials_exception
    
    
    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="User account is inactive"
        )
        
    return user

def require_role(required_role:list[str]):
    def role_checker(
        current_user:User=Depends(get_current_user)
    ):
        if current_user.role not in required_role:
            raise HTTPException(
                status_code=403,
                detail="You don't have permission to perform this action"
            )
        return current_user
        
    return role_checker















