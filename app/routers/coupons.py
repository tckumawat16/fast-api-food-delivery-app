"""
Coupon management routes — only accessible by Admin users.
No way to assign coupons to users or orders, coupons are applied by code during order placement.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from .. import models, schemas
from ..db import get_db
from typing import List

router = APIRouter()

@router.get('/{coupon_code}', response_model=schemas.CouponOut)
def get_coupon_details(coupon_code: str, request: Request, db: Session = Depends(get_db)):
    """
    - Get details of a specific coupon.
    - Only admin can view this details.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Only admin can view coupons")
    coupon = db.query(models.Coupon).filter(models.Coupon.code == coupon_code.upper(),
                                            models.Coupon.is_active).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")
    return coupon

@router.get('/', response_model=schemas.CouponList)
def list_coupons(request: Request, db: Session = Depends(get_db)):
    """
    - List all coupons.
    - Only admin can view this list.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Only admin can view coupons")
    return {"coupons": db.query(models.Coupon).filter(models.Coupon.is_active).all()}

@router.post("/create", response_model=schemas.CouponOut)
def create_coupon(
            payload: schemas.CouponCreate,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    - Converting Code to uppercase.
    - Must start with at least 3 letters.
    - Can contain only alphanumeric characters.
    - Coupon code must be unique.
    - Only admin can create coupons.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Only admin can create coupons")

    import re

    # Convert to uppercase
    payload.code = payload.code.upper()

    # Validate format
    pattern = r"^[A-Z]{3,}[A-Z0-9]*$"
    if not re.match(pattern, payload.code):
        raise HTTPException(
            status_code=400,
            detail="Invalid coupon code. Must start with at least 3 letters and \
                contain only alphanumeric characters."
        )

    existing = db.query(models.Coupon).filter(models.Coupon.code == payload.code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Coupon code already exists")

    coupon = models.Coupon(
        code=payload.code,
        percent_discount=payload.percent_discount,
        is_active=True
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return coupon

@router.patch("/{coupon_id}", response_model=schemas.CouponOut)
def update_coupon(
            coupon_id: int,
            payload: schemas.CouponUpdate,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    - Update the discount percent of a coupon.
    - Coupon code cannot be updated.
    - Only admin can update coupons.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Only admin can update coupons")

    coupon = db.query(models.Coupon).filter(models.Coupon.id == coupon_id,
                                            models.Coupon.is_active).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    coupon.percent_discount = payload.percent_discount
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return coupon

@router.delete("/{coupon_id}", status_code=200)
def delete_coupon(
            coupon_id: int,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    - Soft delete a coupon by marking it as inactive.
    - Inactive coupons won't be applied to orders but will remain in the database for record-keeping.
    - Only admin can delete coupons.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Only admin can delete coupons")

    coupon = db.query(models.Coupon).filter(models.Coupon.id == coupon_id,
                                            models.Coupon.is_active).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    coupon.is_active = False
    db.add(coupon)
    db.commit()
    return {"message": f"Coupon {coupon.code} deleted successfully"}
