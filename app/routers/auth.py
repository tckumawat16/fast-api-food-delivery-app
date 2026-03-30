"""
Authentication endpoints: register and login.
"""
from fastapi import Request, APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .. import schemas, auth, models
from ..db import get_db
from ..schemas import Token

router = APIRouter()

@router.post('/generate-hash')
def generate_hash(password: schemas.PasswordInput, request: Request):
    """
    Generate a hash for a given plain password,
    this is local test API, not a part the task, we can remove it.
    Only admin can access this endpoint.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins can generate password hash"
        )
    return {'generated_hash': auth.hash_password(password.password)}

@router.post('/register', response_model=schemas.UserOut)
def register(user_in: schemas.UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user. Email must be unique.
    """
    if user_in.role not in ("Restaurant Owner", "Customer"):
        # Prevent creation of additional admin accounts for security reasons.
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Invalid role specified") 
    user = db.query(models.User).filter(models.User.email == user_in.email).first()
    if user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Email already registered')
    user = models.User(email=user_in.email, name=user_in.name,
                    password_hash=auth.hash_password(user_in.password),
                    role=user_in.role)
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as e:
        db.rollback()
        # Unique constraint on email violated
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Email already registered')

@router.post('/login', response_model=Token)
def login(form_data: schemas.UserLogin, db: Session = Depends(get_db)):
    """
    Login using email and password (passed in body). Returns JWT token.
    """
    user = db.query(models.User).filter(models.User.email == form_data.email,
                                        models.User.is_active).first()
    if not user or not auth.verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail='Invalid credentials')

    # Update last_login
    user.last_login = __import__('datetime').datetime.utcnow()
    db.add(user)
    db.commit()
    db.refresh(user)
    token = auth.create_access_token(str(user.id))
    return {"access_token": f'Bearer {token}', "user_role": user.role}
