"""
Pydantic schemas for request/response validation and serialization.
Add from_attributes = True to all Pydantic models used to \
    serialize database entities (SQLAlchemy) in your FastAPI responses.
    When we create a schema model (like UserOut) from a SQLAlchemy object,
    it should read the field values from that object’s attributes instead of a dict.
"""
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, EmailStr, condecimal, constr, conint
from datetime import datetime


def fmt_dt(dt: Optional[datetime]) -> Optional[str]:
    return dt.strftime('%Y-%m-%d %H:%M:%S') if dt else None

class CouponCreate(BaseModel):
    code: constr(min_length=6, max_length=20)
    percent_discount: conint(gt=0, le=100)

class CouponUpdate(BaseModel):
    percent_discount: conint(gt=0, le=100)

class CouponOut(BaseModel):
    id: int
    code: str
    percent_discount: int
    is_active: bool
    created_date: Optional[datetime]
    updated_date: Optional[datetime]
    class Config:
        from_attributes = True

class CouponList(BaseModel):
    coupons: List[CouponOut]

class UserRole(str, Enum):
    """
    Represents the allowed role to create the user.
    """
    Customer = "Customer"
    RestaurantOwner = "Restaurant Owner"

class PasswordInput(BaseModel):
    """
    Input for password to generate the password hash, \
        not a part of the task, we can remove it.
    """
    password: constr(min_length=6)

class UserLogin(BaseModel):
    """
    Payload for user login.
    """
    email: EmailStr
    password: constr(min_length=6)

class UserCreate(BaseModel):
    """
    Payload to create a user.
    """
    email: EmailStr
    name: str
    password: constr(min_length=6)
    role: UserRole

class RestaurantOwnerOut(BaseModel):
    id: int
    name: str
    class Config:
        from_attributes = True

class UserOut(BaseModel):
    """
    User response.
    """
    id: int
    email: EmailStr
    name: str
    role: str
    is_active: bool
    created_date: Optional[datetime]
    updated_date: Optional[datetime]
    last_login: Optional[datetime]
    class Config:
        from_attributes = True

class UserList(BaseModel):
    users: List[UserOut]

class Token(BaseModel):
    """
    JWT token response after successful user login.
    """
    access_token: str
    user_role: Optional[str] = None

class PasswordUpdateRequest(BaseModel):
    email: str
    new_password: str

class RestaurantCreate(BaseModel):
    """
    Payload to create a restaurant.
    - For Restaurant Owner → owner_id is assigned to themselves, Admin can optionally assign to an owner.
    - For Admin → owner_id is mandatory and must be a valid Restaurant Owner user ID"""
    name: constr(min_length=6)
    description: constr(min_length=6)
    owner_id: Optional[int] = None # mandatory when Admin creates and assign to an owner

class RestaurantOut(BaseModel):
    """
    Restaurant response.
    """
    id: int
    name: str
    description: str
    owner_id: Optional[int]
    is_active: bool
    created_date: Optional[datetime]
    updated_date: Optional[datetime]
    class Config:
        from_attributes = True

class RestaurantList(BaseModel):
    restaurants: List[RestaurantOut]
    owners: Optional[List[RestaurantOwnerOut]] = None # included only for Admin role when listing restaurants

class RestaurantUpdate(BaseModel):
    name: Optional[constr(min_length=6)] = None
    description: Optional[constr(min_length=6)] = None

class MealCreate(BaseModel):
    """
    Payload to create a meal for the restaurant.
    """
    restaurant_id: int
    name: constr(min_length=3)
    description: constr(min_length=3)
    price: condecimal(max_digits=10, decimal_places=2)

class MealOut(BaseModel):
    """
    Meal response.
    """
    id: int
    restaurant_id: int
    name: str
    description: Optional[str]
    price: condecimal(max_digits=10, decimal_places=2)
    is_active: bool
    created_date: Optional[datetime]
    updated_date: Optional[datetime]
    class Config:
        from_attributes = True

class MealListOut(BaseModel):
    """
    Response for listing meals, includes the list of meals and \
        the role of the user making the request.
    """
    meals: List[MealOut]

class MealUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[condecimal(max_digits=10, decimal_places=2)] = None

class OrderMealCreate(BaseModel):
    """
    Payload to create an order item.
    """
    meal_id: int
    quantity: int

class OrderCreate(BaseModel):
    """
    Payload to create an order for a single restaurant with multiple meals.
    """
    restaurant_id: int
    items: List[OrderMealCreate] # at least one meal with quantity
    tip_amount: Optional[condecimal(max_digits=10, decimal_places=2)] = 0
    coupon_code: Optional[str] = None

class OrderOut(BaseModel):
    """
    Order response.
    """
    id: int
    user_id: int
    restaurant_id: int
    order_date: Optional[datetime]
    tip_amount: Optional[condecimal(max_digits=12, decimal_places=2)]
    total_amount: Optional[condecimal(max_digits=12, decimal_places=2)]
    coupon_code: Optional[str] = None # not maintaining relation with Coupon model, just storing the applied coupon code for reference
    total_discount: Optional[float] = 0.0 # calculated discount
    status: str
    meals: List[MealOut] = []
    class Config:
        from_attributes = True

class OrdersListOut(BaseModel):
    """
    Response for listing orders, includes the list of orders and \
        the role of the user making the request.
    """
    orders: List[OrderOut]
    user_role: str

class OrderStatusUpdate(BaseModel):
    new_status: str

class OrderHistoryOut(BaseModel):
    id: int
    order_id: int
    new_status: str
    old_status: str = None
    date_time: datetime
    class Config:
        from_attributes = True

class OrderHistoryListOut(BaseModel):
    order_history: List[OrderHistoryOut]
