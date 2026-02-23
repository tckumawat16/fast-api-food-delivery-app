"""
Order endpoints with status tracking and order history updates.
"""
from fastapi import Request, APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from ..db import get_db
from .. import models, schemas
from decimal import Decimal

router = APIRouter()

VALID_STATUSES = ('Placed', 'Cancelled', 'Processing', 'In Route', 'Delivered', 'Received')

def add_ordered_meals(orders: List[models.Order], db: Session):
    """
    Helper function to fetch and attach meals to an order.
    """
    for order in orders:
        ordered_meals = (
            db.query(models.Meal)
            .join(models.OrderMeal, models.OrderMeal.meal_id == models.Meal.id)
            .filter(models.OrderMeal.order_id == order.id)
            .all()
        )
        order.meals = ordered_meals

    return orders

@router.post('/create', response_model=schemas.OrderOut)
def create_order(order_in: schemas.OrderCreate, request: Request,
                    db: Session = Depends(get_db)):
    """
    Create an order for a single restaurant with multiple meals.
    Any active user can create an order.
    Restaurant owner can create orders for their restaurant.
    Admin also can create orders for himself.
    The order is created with status 'Placed' and total amount calculated based \
        on meal prices, quantities, tip, and coupon discount if applicable.
    """
    current_user = getattr(request.state, "user", None)
    # Verify restaurant (should be active)
    rest_id = order_in.restaurant_id
    rest = db.query(models.Restaurant).filter(
            models.Restaurant.id == rest_id,
            models.Restaurant.is_active).first()
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail='Restaurant not found')

    # we restricted restaurant owner to only create orders for their restaurant, \
    if current_user.role == "Restaurant Owner" and rest.owner_id != current_user.id:
        msg = "Restaurant Owners can only create orders for their own restaurant"
        msg += f", but you are not owner of restaurant ID: {rest_id}"
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail=msg)

    if not order_in.items or len(order_in.items) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='At least one meal item is required to create an order')
    if order_in.tip_amount and order_in.tip_amount < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Tip amount cannot be negative')

    meal_ids = [item.meal_id for item in order_in.items]
    meals = db.query(models.Meal).filter(models.Meal.id.in_(meal_ids),
                models.Meal.restaurant_id == rest_id,
                models.Meal.is_active).all()
    if len(meals) != len(meal_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='One or more meals not found in restaurant')

    order = models.Order(user_id=current_user.id,
                        restaurant_id=rest_id,
                        status='Placed', tip_amount=order_in.tip_amount or 0)
    db.add(order)
    db.commit()
    db.refresh(order)

    total = Decimal('0')
    for item in order_in.items:
        meal = db.query(models.Meal).filter(
                            models.Meal.id == item.meal_id,
                            models.Meal.is_active).first()
        unit_price = meal.price
        order_meal = models.OrderMeal(order_id=order.id, meal_id=meal.id,
                            quantity=item.quantity, unit_price=unit_price)
        db.add(order_meal)
        total += (Decimal(unit_price) * item.quantity)
    # apply coupon if any (simple percent discount)
    if order_in.coupon_code:
        # comparing code as it as without converting to upper/lower case, \
            # as it's not explicitly mentioned in requirements, \
                # but we can easily change it to case-insensitive if needed
        coupon = db.query(models.Coupon).filter(
                            models.Coupon.code == order_in.coupon_code,
                            models.Coupon.is_active).first()
        if coupon:
            order.coupon_code = order_in.coupon_code
            # if valid coupon, apply discount, otherwise ignore
            discount = (total * Decimal(coupon.percent_discount)) / Decimal(100)
            order.total_discount = float(discount)
            total -= discount
    total += Decimal(order.tip_amount or 0)
    order.total_amount = total # total - discount + tip
    db.add(order)
    db.commit()
    db.refresh(order)
    
    hist = models.OrderHistory(order_id=order.id, old_status=order.status, new_status=order.status)
    db.add(hist)
    db.commit()
    db.refresh(order)

    # Fetch all related meals for this order
    return add_ordered_meals([order], db)[0]

@router.get('/{order_id}', response_model=schemas.OrderOut)
def get_order(order_id: int, request: Request, db: Session = Depends(get_db)):
    """
    Get a specific order by ID.
    """
    current_user = getattr(request.state, "user", None)
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail='Order not found')
    user_role = current_user.role
    current_user_id = current_user.id
    # admin can see any order, customer can see only their own orders,\
        # restaurant owner can see orders for their restaurants
    if (user_role == "Customer" and order.user_id != current_user_id) or \
        (user_role == "Restaurant Owner" and order.restaurant.owner_id != current_user_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Not authorized to view this order.")
    
    return add_ordered_meals([order], db)[0]

@router.get('/list', response_model=schemas.OrdersListOut)
def list_orders(request: Request, db: Session = Depends(get_db)):
    """
    List all orders.
    - Admin can see all orders,
    - customers can see only their own orders,
    - restaurant owners can see orders for their restaurants.
    """
    current_user = getattr(request.state, "user", None)
    # Admin can see all orders
    user_role = current_user.role
    if user_role == "Admin":
        # we can limit the no of orders returned for admin, \
            # but since it's not explicitly mentioned in requirements, \
            # allowing them to see all orders for testing purposes
        orders = db.query(models.Order).all()
        orders = add_ordered_meals(orders, db)
        return {"orders": orders, "user_role": "Admin"}

    # Customer: only their own orders
    elif user_role == "Customer":
        orders = db.query(models.Order).filter(
            models.Order.user_id == current_user.id
        ).all()
        orders = add_ordered_meals(orders, db)
        return {"orders": orders, "user_role": "Customer"}

    # Restaurant Owner: orders for their restaurants
    elif user_role == "Restaurant Owner":
        restaurant_ids = [
            r.id for r in db.query(models.Restaurant)
            .filter(models.Restaurant.owner_id == current_user.id)
        ]
        orders = db.query(models.Order).filter(
            models.Order.restaurant_id.in_(restaurant_ids)
        ).all()
        orders = add_ordered_meals(orders, db)
        return {"orders": orders, "user_role": "Restaurant Owner"}

    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Unauthorized role")

@router.patch('/update-status/{order_id}', response_model=schemas.OrderOut)
def update_order_status(order_id: int, payload: schemas.OrderStatusUpdate,
                        request: Request, db: Session = Depends(get_db)):
    """
    Update order status and append to order_history.
    """
    # Valid transition map
    valid_transactions = {
        "Placed": ["Cancelled", "Processing"],
        "Cancelled": [],
        "Processing": ["In Route"],
        "In Route": ["Delivered"],
        "Delivered": ["Received"],
        "Received": []
    }
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail='Order not found')
    current_user = getattr(request.state, "user", None)
    user_role = current_user.role
    current_user_id = current_user.id
    # admin can update any order, customer can update only their own orders,\
        # restaurant owner can update orders for their restaurants
    if (user_role == "Customer" and order.user_id != current_user_id) or \
        (user_role == "Restaurant Owner" and order.restaurant.owner_id != current_user_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Not authorized to update this order.")
    
        
    new_status = payload.new_status
    if new_status not in VALID_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Invalid status '{new_status}'")
    # Check if transition is allowed
    allowed = valid_transactions.get(order.status, [])
    if new_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot change status from '{order.status}' to '{new_status}'"
        )
    if user_role == "Restaurant Owner" and current_user_id != order.restaurant.owner_id and \
            new_status not in ("Processing", "In Route", "Delivered", "Cancelled"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Restaurant Owners can only update to Processing, In Route, or Delivered or Cancelled")
    if user_role == "Customer" and new_status not in ("Cancelled", "Received"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Customers can only update to Cancelled or Received")
    old = order.status
    order.status = new_status
    db.add(order)
    hist = models.OrderHistory(order_id=order.id, old_status=old, new_status=new_status)
    db.add(hist)
    db.commit()
    db.refresh(order)
    # Fetch all related meals for this order
    return add_ordered_meals([order], db)[0]

@router.get("/{order_id}/history", response_model=schemas.OrderHistoryListOut)
def get_order_history(
            order_id: int,
            request: Request,
            db: Session = Depends(get_db)
        ):
    """
    Get order history by order_id.
    - Order must belong to the current user or the restaurant owner/admin.
    - History sorted by date_time (latest first).
    """
    current_user = getattr(request.state, "user", None)

    # Validate order
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Access control: only the customer who placed it, the restaurant owner, or admin
    restaurant = db.query(models.Restaurant).filter(models.Restaurant.id == order.restaurant_id).first()
    if (
            current_user.role != "Admin"
            and order.user_id != current_user.id
            and (not restaurant or restaurant.owner_id != current_user.id)
        ):
        raise HTTPException(status_code=403, detail="Not authorized to view this order")

    # Fetch and sort order history
    order_history = (
            db.query(models.OrderHistory)
            .filter(models.OrderHistory.order_id == order_id)
            .order_by(models.OrderHistory.date_time.desc())
            .all()
        )

    if not order_history:
        raise HTTPException(status_code=404, detail="No history found for this order")

    return schemas.OrderHistoryListOut(order_history=order_history)
