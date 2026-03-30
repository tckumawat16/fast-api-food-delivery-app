"""
Restaurant endpoints.
"""
from fastapi import Request, APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..db import get_db
from .. import models, schemas
from typing import List

router = APIRouter()

@router.post('/create', response_model=schemas.RestaurantOut)
def create_restaurant(
            r_in: schemas.RestaurantCreate,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    Create a new restaurant.
    - Restaurant Owner can create only for themselves.
    - Admin can create and optionally specify a valid owner_id (Restaurant Owner).
    """
    current_user = getattr(request.state, "user", None)

    if current_user.role not in ("Restaurant Owner", "Admin"):
        raise HTTPException(status_code=403, detail="Not authorized to create a restaurant")

    # For Restaurant Owner → assign to themselves
    if current_user.role == "Restaurant Owner":
        owner_id = current_user.id

    # For Admin → optionally assign provided owner_id (must exist and be an owner)
    elif current_user.role == "Admin":
        if hasattr(r_in, "owner_id") and r_in.owner_id:
            owner = db.query(models.User).filter(models.User.id == r_in.owner_id).first()
            if not owner or owner.role != "Restaurant Owner":
                msg = f"User with ID {r_in.owner_id} is not a valid Restaurant Owner"
                raise HTTPException(status_code=400, detail=msg)
            owner_id = r_in.owner_id
        else:
            msg = "Missing key 'owner_id' in requested payload body for restaurant creation by Admin"
            if not r_in.owner_id:
                msg = f"Invalid Owner ID ({r_in.owner_id}) provided."
            raise HTTPException(status_code=400, detail=msg)

    rest = models.Restaurant(
        name=r_in.name,
        description=r_in.description,
        owner_id=owner_id
    )
    db.add(rest)
    db.commit()
    db.refresh(rest)
    return rest

@router.get('/list', response_model=schemas.RestaurantList)
def list_restaurants(request: Request, db: Session = Depends(get_db)):
    """
    List restaurants.
    - Admin/Customer: see all restaurants.
    - Restaurant Owner: see only their own restaurants.
    """
    current_user = getattr(request.state, "user", None)

    if current_user.role == "Admin":
        owners_list = [
            {"id": row.id, "name": row.name}
            for row in db.query(models.User.id, models.User.name)
                .filter(models.User.role == "Restaurant Owner",
                        models.User.is_active)
                .all()
        ]
        return {"restaurants": db.query(models.Restaurant).filter(models.Restaurant.is_active).all(),
                "owners": owners_list}

    if current_user.role == "Restaurant Owner":
        return {"restaurants": db.query(models.Restaurant).filter(
            models.Restaurant.owner_id == current_user.id,
            models.Restaurant.is_active).all()}

    # Admin or Customer can view all
    return {"restaurants": db.query(models.Restaurant).all()}

@router.get('/{restaurant_id}', response_model=schemas.RestaurantOut)
def get_restaurant(
            restaurant_id: int,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    Get a restaurant details by id.
    - Restaurant Owner can access only their own restaurants.
    - Admin/Customer can access any.
    """
    current_user = getattr(request.state, "user", None)

    rest = db.query(models.Restaurant).filter(models.Restaurant.id == restaurant_id,
                                            models.Restaurant.is_active).first()
    if not rest:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    if current_user.role == "Restaurant Owner" and rest.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this restaurant")

    return rest

@router.patch("/{restaurant_id}", response_model=schemas.RestaurantOut)
def update_restaurant(
            restaurant_id: int,
            payload: schemas.RestaurantUpdate,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    Update restaurant fields (name, description).
    At least one field required.
    Only Admin or Restaurant Owner can update.
    """
    current_user = getattr(request.state, "user", None)

    restaurant = db.query(models.Restaurant).filter(
                    models.Restaurant.id == restaurant_id,
                    models.Restaurant.is_active).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Only admin or restaurant owner can update
    if current_user.role != "Admin" and restaurant.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this restaurant")

    if not any([payload.name, payload.description]):
        msg = "At least one field (name or description or both) must be provided for update"
        raise HTTPException(status_code=400, detail=msg)

    if payload.name:
        restaurant.name = payload.name
    if payload.description:
        restaurant.description = payload.description

    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)
    return restaurant

@router.delete("/{restaurant_id}", status_code=200)
def delete_restaurant(
            restaurant_id: int,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    Soft delete a restaurant.
    Only Admin or Restaurant Owner can delete.
    """
    current_user = getattr(request.state, "user", None)

    restaurant = db.query(models.Restaurant).filter(models.Restaurant.id == restaurant_id,
                                                    models.Restaurant.is_active).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Only admin or owner can delete
    if current_user.role != "Admin" and restaurant.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this restaurant")

    restaurant.is_active = False
    db.add(restaurant)
    db.commit()
    return {"message": f"Restaurant '{restaurant.name}' deleted successfully"}
