"""
Meal endpoints.
"""
from fastapi import Request, APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..db import get_db
from .. import models, schemas
from typing import List

router = APIRouter()

@router.post('/create', response_model=schemas.MealOut)
def create_meal(m_in: schemas.MealCreate, request: Request, db: Session = Depends(get_db)):
    """
    Create a meal for a restaurant.
    - Restaurant Owner can create meals only for their own restaurants.
    - Admin can create meals for any restaurant.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role not in ("Restaurant Owner", "Admin"):
        raise HTTPException(status_code=403, detail="Not authorized to create a meal")

    # verify restaurant exists
    rest = db.query(models.Restaurant).filter(models.Restaurant.id == m_in.restaurant_id).first()
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail='Restaurant not found')

    # For Restaurant Owner → verify ownership of the restaurant
    if current_user.role == "Restaurant Owner" and rest.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Not authorized to create meals for this restaurant")
    
    
    # is_active or not does not matter.
    already_exists = db.query(models.Meal).filter(
        models.Meal.restaurant_id == m_in.restaurant_id,
        func.lower(models.Meal.name) == func.lower(m_in.name)).first()
    if already_exists:
        msg=f"Meal with name '{m_in.name}' already exists for this restaurant"
        raise HTTPException(status_code=400, detail=msg)

    meal = models.Meal(
        restaurant_id=m_in.restaurant_id,
        name=m_in.name,
        description=m_in.description,
        price=m_in.price
    )
    db.add(meal)
    db.commit()
    db.refresh(meal)
    return meal

@router.get('/list', response_model=schemas.MealListOut)
def list_meals(request: Request, db: Session = Depends(get_db)):
    """
    List is_active=True meals for the user.
    - Admin: see all meals for all restaurants.
    - Restaurant Owner: see meals only for their own restaurant(s).
    - Customer: Do not allow. [Check /restaurant/{restaurant_id} endpoint to see meals for a restaurant]
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role == "Customer":
        raise HTTPException(status_code=403, detail="Not authorized to view list of meals")

    if current_user.role == "Restaurant Owner":
        # Get restaurant(s) owned by this owner
        restaurants = db.query(models.Restaurant).filter(
            models.Restaurant.owner_id == current_user.id,
            models.Restaurant.is_active).all()
        restaurant_ids = [r.id for r in restaurants]
        meals = db.query(models.Meal).filter(
            models.Meal.restaurant_id.in_(restaurant_ids),
            models.Meal.is_active).all()
        return {
                "meals": meals
            }

    # admin
    meals = db.query(models.Meal).filter(models.Meal.is_active).all()

    return {
        "meals": meals
    }

@router.get('/restaurant/{restaurant_id}', response_model=schemas.MealListOut)
def list_meals_by_restaurant(restaurant_id: int, request: Request, db: Session = Depends(get_db)):
    """
    List meals for a restaurant.
    - Admin/Customer: see all meals for the restaurant.
    - Restaurant Owner: see meals only for their own restaurant.
    """
    current_user = getattr(request.state, "user", None)
    if current_user.role == "Restaurant Owner":
        # Verify ownership of the restaurant
        rest = db.query(models.Restaurant).filter(models.Restaurant.id == restaurant_id,
                                                models.Restaurant.is_active).first()
        if not rest:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                detail='Restaurant not found')
        if rest.owner_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Not authorized to view meals for this restaurant")

    return {
        "meals": db.query(models.Meal).filter(
            models.Meal.restaurant_id == restaurant_id,
            models.Meal.is_active).all()
        }

@router.delete("/{meal_id}", status_code=200)
def delete_meal(meal_id: int, request: Request, db: Session = Depends(get_db)):
    """
    Soft delete a meal.
    Only Admin or Restaurant Owner of the meal can delete.
    """
    current_user = getattr(request.state, "user", None)

    meal = db.query(models.Meal).filter(models.Meal.id == meal_id,
                                        models.Meal.is_active).first()
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")

    restaurant = db.query(models.Restaurant).filter(
        models.Restaurant.id == meal.restaurant_id,
        models.Restaurant.is_active).first()
    if not restaurant:
        # this case can be ignored as meal is active but restaurant is not active.\
            # But to be safe, we can check and return 404 if restaurant is not found.
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Only admin or owner of this restaurant can delete
    if current_user.role != "Admin" and restaurant.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this meal")

    meal.is_active = False
    db.add(meal)
    db.commit()
    return {"message": f"Meal '{meal.name}' deleted successfully"}

@router.patch("/{meal_id}", response_model=schemas.MealOut)
def update_meal(meal_id: int, payload: schemas.MealUpdate, request: Request, db: Session = Depends(get_db)):
    """
    Update meal (name, description, price).
    At least one field required.
    Only Admin or Owner can update.
    """
    current_user = getattr(request.state, "user", None)

    meal = db.query(models.Meal).filter(models.Meal.id == meal_id,
                                        models.Meal.is_active).first()
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")

    restaurant = db.query(models.Restaurant).filter(
                    models.Restaurant.id == meal.restaurant_id,
                    models.Restaurant.is_active).first()
    if not restaurant:
        # Restaurant should be active if meal is active, \
            # but to be safe we can check and return 404 if restaurant is not found.
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Only admin or owner of this restaurant can update
    if current_user.role != "Admin" and restaurant.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this meal")

    if not any([payload.name, payload.description, payload.price]):
        raise HTTPException(status_code=400,
                    detail="At least one field (name, description, price) must be provided for update")

    if payload.name:
        # is_active or not does not matter.
        already_exists = db.query(models.Meal).filter(
            models.Meal.restaurant_id == meal.restaurant_id,
            models.Meal.id != meal_id, # exclude current meal
            func.lower(models.Meal.name) == func.lower(payload.name)).first()
        if already_exists:
            msg=f"Meal with name '{payload.name}' already exists for this restaurant"
            raise HTTPException(status_code=400, detail=msg)
        meal.name = payload.name
    if payload.description:
        meal.description = payload.description
    if payload.price:
        meal.price = payload.price

    db.add(meal)
    db.commit()
    db.refresh(meal)
    return meal
