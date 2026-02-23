"""
User-related endpoints (read-only and admin operations).
"""
from fastapi import Request, APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..db import get_db
from .. import models, schemas, auth
from typing import List

router = APIRouter()

@router.get('/list', response_model=schemas.UserList)
def list_users(request: Request, db: Session = Depends(get_db)):
    """
    List all users. Only Admin can access this endpoint.
    Returns a list of users with their details irrespective user is active or not.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins can view user details"
        )
    users = db.query(models.User).order_by(models.User.id).all() # include inactive users as well
    return schemas.UserList(users=users)

@router.get('/{user_id}', response_model=schemas.UserOut)
def get_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    """
    Get a user information by id.
    Allow read operation to admin or the user themselves.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin" and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins can view user details"
        )
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail='User not found')
    return user

@router.delete('/{user_id}')
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    """
    Delete a user by ID.
    Prevent deletion of the built-in admin account (admin@toptal.com).
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins can delete users"
        )
    user = db.query(models.User).filter(
            models.User.id == user_id, models.User.is_active).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="User not found")

    if user.role == "Admin" and current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot delete own admin account"
        )
    # Protect built-in admin account
    if user.role == "Admin" and user.email.lower() == "admin@toptal.com":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot delete built-in admin account"
        )

    # db.delete(user) hard delete, we will do soft delete to keep data integrity and avoid orphan records
    # Soft delete
    db.query(models.User).filter(models.User.id == user_id).update({"is_active": False})
    db.commit()
    return {"detail": f"User with ID {user_id} deleted successfully"}

@router.patch("/update-password", status_code=200)
def update_user_password(
            payload: schemas.PasswordUpdateRequest,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    Update password for the given user email.
    - Update password only if the user is active.
    - Admin can update any active user's password.
    - Non-admin users can update only their own password.
    """
    current_user = getattr(request.state, "user", None)

    # Find the target user by email
    target_user = db.query(models.User).filter(models.User.email == payload.email,
                                    models.User.is_active).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    # Permission check
    if current_user.role != "Admin" and current_user.email != target_user.email:
        raise HTTPException(status_code=403, detail="Not authorized to update this password, \
            you can update for your own account only")

    # Hash and update password
    hashed_pw = auth.hash_password(payload.new_password)
    target_user.password_hash = hashed_pw
    db.add(target_user)
    db.commit()

    return {"message": f"Password updated successfully for {payload.email}"}