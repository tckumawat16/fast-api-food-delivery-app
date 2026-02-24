DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_database WHERE datname = 'food_delivery_db') THEN
    -- Create a database for the Food delivery api service
        CREATE DATABASE food_delivery_db;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'toptal_test_user') THEN
        -- Create an application user
        CREATE USER toptal_test_user WITH PASSWORD 'Password123';
    END IF;
END $$;

-- Connect to the new database
\c food_delivery_db;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE food_delivery_db TO toptal_test_user;

-- Optionally make schema if not public
CREATE SCHEMA IF NOT EXISTS food_delivery_schema AUTHORIZATION toptal_test_user;

-- Grant usage permissions
GRANT USAGE ON SCHEMA food_delivery_schema TO toptal_test_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA food_delivery_schema TO toptal_test_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA food_delivery_schema TO toptal_test_user;

-- Set default search path for user
ALTER ROLE toptal_test_user SET search_path TO food_delivery_schema, public;
SET search_path TO food_delivery_schema, public;

-- PostgreSQL schema for delivery app (using BIGSERIAL primary keys)

-- Common function to auto-update the updated_date column
CREATE OR REPLACE FUNCTION trigger_set_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_date = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- users table
CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('Customer', 'Restaurant Owner', 'Admin')),
    created_date TIMESTAMP NOT NULL DEFAULT now(),
    updated_date TIMESTAMP NOT NULL DEFAULT now(),
    last_login TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TRIGGER set_users_timestamp
BEFORE UPDATE ON users
FOR EACH ROW
EXECUTE PROCEDURE trigger_set_timestamp();

-- restaurants table
CREATE TABLE IF NOT EXISTS restaurants (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    owner_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_date TIMESTAMP NOT NULL DEFAULT now(),
    updated_date TIMESTAMP NOT NULL DEFAULT now(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TRIGGER set_restaurants_timestamp
BEFORE UPDATE ON restaurants
FOR EACH ROW
EXECUTE PROCEDURE trigger_set_timestamp();

-- meals table
CREATE TABLE IF NOT EXISTS meals (
    id BIGSERIAL PRIMARY KEY,
    restaurant_id BIGINT REFERENCES restaurants(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    price NUMERIC(10,2) NOT NULL CHECK (price >= 0),
    created_date TIMESTAMP NOT NULL DEFAULT now(),
    updated_date TIMESTAMP NOT NULL DEFAULT now(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TRIGGER set_meals_timestamp
BEFORE UPDATE ON meals
FOR EACH ROW
EXECUTE PROCEDURE trigger_set_timestamp();

-- orders table
CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    restaurant_id BIGINT REFERENCES restaurants(id) ON DELETE SET NULL,
    order_date TIMESTAMP NOT NULL DEFAULT now(),
    tip_amount NUMERIC(10,2) DEFAULT 0 CHECK (tip_amount >= 0),
    coupon_code TEXT,
    total_discount NUMERIC(12,2) DEFAULT 0 CHECK (total_discount >= 0),
    total_amount NUMERIC(12,2) DEFAULT 0 CHECK (total_amount >= 0),
    status TEXT NOT NULL DEFAULT 'Placed'
        CHECK (status IN ('Placed', 'Cancelled', 'Processing',
                        'In Route', 'Delivered', 'Received')),
    created_date TIMESTAMP NOT NULL DEFAULT now(),
    updated_date TIMESTAMP NOT NULL DEFAULT now(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TRIGGER set_orders_timestamp
BEFORE UPDATE ON orders
FOR EACH ROW
EXECUTE PROCEDURE trigger_set_timestamp();

-- order_meals table (association between orders and meals)
CREATE TABLE IF NOT EXISTS order_meals (
    id BIGSERIAL PRIMARY KEY,
    order_id BIGINT REFERENCES orders(id) ON DELETE CASCADE,
    meal_id BIGINT REFERENCES meals(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10,2) NOT NULL,
    created_date TIMESTAMP NOT NULL DEFAULT now()
);

-- order_history table
CREATE TABLE IF NOT EXISTS order_history (
    id BIGSERIAL PRIMARY KEY,
    order_id BIGINT REFERENCES orders(id) ON DELETE CASCADE,
    old_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    date_time TIMESTAMP NOT NULL DEFAULT now()
);

-- coupons table
CREATE TABLE IF NOT EXISTS coupons (
    id BIGSERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    percent_discount INTEGER NOT NULL CHECK (percent_discount > 0 AND percent_discount <= 100),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_date TIMESTAMP NOT NULL DEFAULT now(),
    updated_date TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TRIGGER set_coupons_timestamp
BEFORE UPDATE ON coupons
FOR EACH ROW
EXECUTE PROCEDURE trigger_set_timestamp();

-- Insert a built-in admin account (cannot be deleted using API)
INSERT INTO users (email, name, password_hash, role)
-- Plain password is 'Password123' hashed with bcrypt==4.2.1 and passlib==1.7.4
VALUES ('admin@toptal.com', 'Admin', '$2b$12$30aK4GW2vL6K2AHauEJoQexzy8EpjOsd5sUCuldr9/xBH/S43C27q', 'Admin')
ON CONFLICT (email) DO NOTHING;

-- talbe ownership
ALTER TABLE users OWNER TO toptal_test_user;
ALTER TABLE restaurants OWNER TO toptal_test_user;
ALTER TABLE meals OWNER TO toptal_test_user;
ALTER TABLE orders OWNER TO toptal_test_user;
ALTER TABLE order_meals OWNER TO toptal_test_user;
ALTER TABLE order_history OWNER TO toptal_test_user;
ALTER TABLE coupons OWNER TO toptal_test_user;
