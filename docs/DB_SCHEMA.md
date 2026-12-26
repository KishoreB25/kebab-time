# DB Schema (Postgres)

## Core Tables (Phases 2–7)

```sql
CREATE TABLE users (
  id uuid PRIMARY KEY,
  email text UNIQUE,
  password_hash text,
  is_eval boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE profiles (
  user_id uuid PRIMARY KEY REFERENCES users ON DELETE CASCADE,
  diet text NOT NULL CHECK (diet IN ('veg','jain','eggetarian','nonveg')),
  allergens text[] NOT NULL DEFAULT '{}',
  budget int NOT NULL DEFAULT 500 CHECK (budget > 0),
  city text NOT NULL CHECK (city IN ('Bengaluru','Mumbai','Delhi','Hyderabad','Chennai','Pune')),
  address text,
  lat double precision NOT NULL,
  lng double precision NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE api_tokens (
  token_hash text PRIMARY KEY,                      -- SHA-256 hex digest only; never store raw token
  token_prefix text NOT NULL,                       -- first 8 chars for display/revoke UI
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('session','mcp','eval')),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz
);

CREATE TABLE restaurants (
  id text PRIMARY KEY,                              -- keep dataset ids R001..R120
  name text NOT NULL,
  city text NOT NULL,
  cuisine text NOT NULL,
  description text,                                 -- stored for completeness; NEVER selected in API/MCP/prompt
  lat double precision NOT NULL,
  lng double precision NOT NULL,
  rating numeric(2,1) NOT NULL,
  open_hours text NOT NULL,                         -- display-only; is_open controls ordering
  is_open boolean NOT NULL,
  price_band int NOT NULL CHECK (price_band BETWEEN 1 AND 4)  -- dataset currently uses 1..3
);

CREATE TABLE dishes (
  id text PRIMARY KEY,                              -- keep dataset ids D0001..D3000
  restaurant_id text NOT NULL REFERENCES restaurants,
  name text NOT NULL,
  veg_type text NOT NULL CHECK (veg_type IN ('veg','egg','nonveg')),
  jain_friendly boolean NOT NULL,
  spice_level int NOT NULL CHECK (spice_level BETWEEN 0 AND 5),  -- dataset includes 0!
  allergens text[] NOT NULL DEFAULT '{}',
  price int NOT NULL CHECK (price > 0),
  prep_minutes int NOT NULL CHECK (prep_minutes > 0),
  rating numeric(2,1) NOT NULL
);

CREATE TABLE carts (
  user_id uuid PRIMARY KEY REFERENCES users ON DELETE CASCADE,
  restaurant_id text REFERENCES restaurants,
  version int NOT NULL DEFAULT 0,
  max_total int CHECK (max_total IS NULL OR max_total > 0),
  exclude_allergens text[] NOT NULL DEFAULT '{}',
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cart_items (
  user_id uuid REFERENCES carts ON DELETE CASCADE,
  dish_id text REFERENCES dishes,
  quantity int NOT NULL CHECK (quantity BETWEEN 1 AND 50),
  PRIMARY KEY (user_id, dish_id)
);

CREATE TABLE confirmations (
  id text PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  cart_version int NOT NULL,
  cart_hash text NOT NULL,
  total int NOT NULL CHECK (total > 0),
  level int NOT NULL DEFAULT 1 CHECK (level IN (1, 2)),
  parent_id text REFERENCES confirmations(id),      -- level=2 points to consumed level=1 id
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  used_at timestamptz
);

CREATE TABLE orders (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  restaurant_id text NOT NULL REFERENCES restaurants,
  confirmation_id text NOT NULL UNIQUE REFERENCES confirmations,  -- DB-level double-spend guard
  total int NOT NULL CHECK (total > 0),
  eta_minutes int NOT NULL CHECK (eta_minutes > 0),
  placed_at timestamptz NOT NULL DEFAULT now(),
  cancelled_at timestamptz
);

CREATE TABLE order_items (
  order_id uuid REFERENCES orders ON DELETE CASCADE,
  dish_id text NOT NULL,
  name text NOT NULL,
  unit_price int NOT NULL CHECK (unit_price > 0),
  quantity int NOT NULL CHECK (quantity BETWEEN 1 AND 50),
  PRIMARY KEY (order_id, dish_id)
);

CREATE TABLE chat_messages (
  id bigserial PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  session_id uuid NOT NULL,
  role text NOT NULL CHECK (role IN ('user','assistant','tool','system_event')),
  content jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_api_tokens_user ON api_tokens (user_id, kind);
CREATE INDEX idx_restaurants_city_cuisine ON restaurants (city, cuisine) WHERE is_open = true;
CREATE INDEX idx_dishes_restaurant ON dishes (restaurant_id);
CREATE INDEX idx_confirmations_user_active ON confirmations (user_id, expires_at) WHERE used_at IS NULL;
CREATE INDEX idx_orders_user_placed ON orders (user_id, placed_at DESC);
CREATE INDEX idx_chat_messages_session ON chat_messages (user_id, session_id, id);
```

## Optional Stretch Tables (Phase 11 — Group Orders Bonus ONLY)

```sql
CREATE TABLE group_orders (
  id uuid PRIMARY KEY,
  code text UNIQUE NOT NULL,                        -- short shareable link code
  host_user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  restaurant_id text NOT NULL REFERENCES restaurants,
  strictest_diet text NOT NULL CHECK (strictest_diet IN ('veg','jain','eggetarian','nonveg')),
  union_allergens text[] NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','LOCKED','PLACED','CANCELLED')),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);

CREATE TABLE group_order_items (
  id uuid PRIMARY KEY,
  group_id uuid NOT NULL REFERENCES group_orders ON DELETE CASCADE,
  participant_name text NOT NULL,
  dish_id text NOT NULL REFERENCES dishes,
  quantity int NOT NULL CHECK (quantity BETWEEN 1 AND 20),
  added_at timestamptz NOT NULL DEFAULT now()
);
```

## Notes
- Order status (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED` / `CANCELLED`) is **derived** from `placed_at` and `cancelled_at`, never stored.
- Keep dataset IDs unchanged (`R001`–`R120`, `D0001`–`D3000`).
- `restaurants.description` is seeded strictly for completeness and **never** returned by any service query, API endpoint, MCP tool, or LLM prompt.
