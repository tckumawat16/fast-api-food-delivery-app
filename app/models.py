"""
SQLAlchemy models for the delivery application.
"""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Numeric, ForeignKey, Integer, Text, Boolean
from sqlalchemy.orm import relationship
from .db import Base

def now_ts():
    return datetime.utcnow()

class User(Base):
    """
    User role - Customers or Restaurant Owner.
    """
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False)  # 'Customer' | 'Restaurant Owner'
    created_date = Column(DateTime, default=now_ts, nullable=False)
    updated_date = Column(DateTime, default=now_ts, onupdate=now_ts, nullable=False)
    last_login = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    restaurants = relationship('Restaurant', back_populates='owner')

class Restaurant(Base):
    """
    Restaurant entity.
    """
    __tablename__ = 'restaurants'
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text)
    owner_id = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    created_date = Column(DateTime, default=now_ts, nullable=False)
    updated_date = Column(DateTime, default=now_ts, onupdate=now_ts, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    owner = relationship('User', back_populates='restaurants')
    meals = relationship('Meal', back_populates='restaurant', cascade='all, delete-orphan')

class Meal(Base):
    """
    Meal offered by a restaurant.
    """
    __tablename__ = 'meals'
    id = Column(Integer, primary_key=True)
    restaurant_id = Column(Integer, ForeignKey('restaurants.id',
                            ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text)
    price = Column(Numeric(10,2), nullable=False)
    created_date = Column(DateTime, default=now_ts, nullable=False)
    updated_date = Column(DateTime, default=now_ts, onupdate=now_ts, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    restaurant = relationship('Restaurant', back_populates='meals')

class Order(Base):
    """
    Order placed by a user for a single restaurant (one-to-many to meals via order_meals).
    """
    __tablename__ = 'orders'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    restaurant_id = Column(Integer, ForeignKey('restaurants.id', ondelete='SET NULL'))
    order_date = Column(DateTime, default=now_ts, nullable=False)
    tip_amount = Column(Numeric(10,2), default=0)
    coupon_code = Column(String) # not maintaining relation with Coupon model, just storing the applied coupon code for reference
    total_discount = Column(Numeric(12,2), default=0, nullable=False)
    total_amount = Column(Numeric(12,2), default=0)
    status = Column(String, nullable=False)
    created_date = Column(DateTime, default=now_ts, nullable=False)
    updated_date = Column(DateTime, default=now_ts, onupdate=now_ts, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    restaurant = relationship("Restaurant")
    order_meals = relationship('OrderMeal', back_populates='order', cascade='all, delete-orphan')
    history = relationship('OrderHistory', back_populates='order', cascade='all, delete-orphan')

class OrderMeal(Base):
    """
    Association table for orders and meals with quantities.
    """
    __tablename__ = 'order_meals'
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('orders.id', ondelete='CASCADE'))
    meal_id = Column(Integer, ForeignKey('meals.id', ondelete='RESTRICT'))
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10,2), nullable=False)
    created_date = Column(DateTime, default=now_ts, nullable=False)
    order = relationship('Order', back_populates='order_meals')
    meal = relationship('Meal')

class OrderHistory(Base):
    """
    Stores status change history for an order.
    """
    __tablename__ = 'order_history'
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('orders.id', ondelete='CASCADE'))
    old_status = Column(String, nullable=False)
    new_status = Column(String, nullable=False)
    date_time = Column(DateTime, default=now_ts, nullable=False)
    order = relationship('Order', back_populates='history')

class Coupon(Base):
    """
    Coupon for percentage discount.
    """
    __tablename__ = 'coupons'
    id = Column(Integer, primary_key=True)
    code = Column(String, unique=True, nullable=False)
    percent_discount = Column(Integer, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_date = Column(DateTime, default=now_ts, nullable=False)
    updated_date = Column(DateTime, default=now_ts, onupdate=now_ts, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
