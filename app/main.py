"""
FastAPI application entrypoint.

Run with:
    uvicorn app.main:app --reload
"""
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from .routers import auth, users, restaurants, meals, orders, coupons
from .db import engine, Base
from app.auth import verify_token_dependency

app = FastAPI(title='Delivery API',
            description="API for managing restaurants and users",
            version="1.0.0",
            contact={
                "name": "Admin",
                "email": "admin@toptal.com"
            },
            dependencies=[Depends(verify_token_dependency)])

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for dev (later restrict)
    allow_credentials=True,
    allow_methods=["*"],  # IMPORTANT
    allow_headers=["*"],  # IMPORTANT
)

# Create tables if not created (SQLAlchemy meta)
Base.metadata.create_all(bind=engine)

app.include_router(auth.router, prefix='/auth', tags=['Auth'])
app.include_router(users.router, prefix='/users', tags=['Users'])
app.include_router(restaurants.router, prefix='/restaurants', tags=['Restaurants'])
app.include_router(meals.router, prefix='/meals', tags=['Meals'])
app.include_router(orders.router, prefix='/orders', tags=['Orders'])
app.include_router(coupons.router, prefix="/coupons", tags=["Coupons"])

@app.get('/health-status')
def ping():
    """
    Health check endpoint.
    """
    return {'status': 'OK'}
