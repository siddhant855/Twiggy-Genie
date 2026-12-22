CREATE SCHEMA IF NOT EXISTS twiggy;
REVOKE ALL ON SCHEMA twiggy FROM PUBLIC;
SET LOCAL search_path TO twiggy, pg_catalog;

CREATE TABLE IF NOT EXISTS restaurants (
  id text PRIMARY KEY,
  name text NOT NULL,
  city text NOT NULL,
  cuisine text NOT NULL,
  lat double precision NOT NULL,
  lng double precision NOT NULL,
  rating double precision NOT NULL,
  open_hours text NOT NULL,
  is_open boolean NOT NULL,
  price_band int NOT NULL CHECK (price_band BETWEEN 1 AND 4)
);
CREATE INDEX IF NOT EXISTS restaurants_city ON restaurants(city, is_open, cuisine);
CREATE TABLE IF NOT EXISTS dishes (
  id text PRIMARY KEY,
  restaurant_id text NOT NULL REFERENCES restaurants(id),
  name text NOT NULL,
  veg_type text NOT NULL CHECK (veg_type IN ('veg','egg','nonveg')),
  jain_friendly boolean NOT NULL,
  spice_level int NOT NULL CHECK (spice_level BETWEEN 0 AND 5),
  allergens text[] NOT NULL,
  price int NOT NULL CHECK (price > 0),
  prep_minutes int NOT NULL CHECK (prep_minutes > 0),
  rating double precision NOT NULL,
  CHECK (NOT jain_friendly OR veg_type='veg'),
  CHECK (veg_type <> 'egg' OR 'egg'=ANY(allergens))
);
CREATE INDEX IF NOT EXISTS dish_menu ON dishes(restaurant_id,price);
CREATE TABLE IF NOT EXISTS accounts (
  id uuid PRIMARY KEY,
  email text UNIQUE,
  password_hash text,
  profile jsonb NOT NULL,
  expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((email IS NULL) = (password_hash IS NULL))
);
CREATE TABLE IF NOT EXISTS sessions (
  id uuid PRIMARY KEY,
  owner uuid NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS carts (
  owner uuid PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
  items jsonb NOT NULL DEFAULT '{}',
  limits jsonb NOT NULL DEFAULT '{}',
  version bigint NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS previews (
  owner uuid PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
  digest text UNIQUE NOT NULL,
  snapshot jsonb NOT NULL,
  phase int NOT NULL CHECK (phase IN (1,2)),
  expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
  id uuid PRIMARY KEY,
  owner uuid NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  receipt_hash text UNIQUE NOT NULL,
  snapshot jsonb NOT NULL,
  status text NOT NULL CHECK (status IN ('PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','CANCELLED')),
  step_seconds int NOT NULL CHECK (step_seconds > 0),
  placed_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS recent_orders ON orders(owner,placed_at DESC);
CREATE INDEX IF NOT EXISTS pending_orders ON orders(placed_at) WHERE status NOT IN ('CANCELLED','DELIVERED');
CREATE TABLE IF NOT EXISTS invites (
  digest text PRIMARY KEY,
  owner uuid NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);
