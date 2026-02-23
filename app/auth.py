"""
Authentication utilities: password hashing and JWT token handling.
"""
from typing import Optional
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from datetime import datetime, timedelta
import jwt, os
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from app.db import get_db
from app import models

load_dotenv()
SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret')
ALGORITHM = 'HS256'
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES', '60'))

pwd_context = CryptContext(schemes=['bcrypt'], deprecated='auto')

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """
    Decode JWT token, verify it, and return the current user.
    """
    SECRET_KEY = os.getenv("SECRET_KEY")
    ALGORITHM = "HS256"

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Invalid authentication token")

        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="User not found")
        return user

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Token expired, please login again")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid token")

def verify_token_dependency(request: Request, db: Session = Depends(get_db),
                            token: Optional[str] = None):
    """
    Global dependency to verify JWT for protected routes.
    Routes like /auth/login, /auth/register, or /ping can skip it.
    """
    # Skip public endpoints *before* extracting the token
    public_paths = ("/auth/login", "/auth/register", "/health-status", "/docs", "/openapi.json")
    if any(request.url.path.startswith(path) for path in public_paths):
        return None

    # Now extract token manually from header
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")

    token = auth_header.split(" ")[1]

    # Validate token and attach user to request.state
    user = get_current_user(token, db)
    request.state.user = user

def hash_password(password: str) -> str:
    """
    Hash a plain password.
    """
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    """
    Verify a password against its hash.
    """
    return pwd_context.verify(plain, hashed)

def create_access_token(subject: str) -> str:
    """
    Create a JWT token for a given subject (user id or email).
    """
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {'sub': subject, 'exp': expire}
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token

def decode_access_token(token: str):
    """
    Decode a JWT token and return payload or raise exception.
    """
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
