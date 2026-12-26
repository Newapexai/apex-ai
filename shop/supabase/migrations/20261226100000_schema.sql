-- Storefront schema. All money is numeric MDL; EUR is a display currency with the rate stored on each order.

create extension if not exists pgcrypto with schema extensions;

-- ---------------------------------------------------------------------------
-- Types
-- ---------------------------------------------------------------------------
create type public.app_role as enum ('customer', 'staff', 'admin');
create type public.product_kind as enum ('scooter', 'ebike', 'dirtbike', 'accessory', 'part');
create type public.product_status as enum ('draft', 'active', 'archived');
create type public.suspension_kind as enum ('none', 'front', 'rear', 'dual');
create type public.motor_layout as enum ('hub', 'dual_hub', 'mid');
create type public.brake_kind as enum ('hydraulic_disc', 'mechanical_disc', 'drum', 'electronic', 'rim');
create type public.order_status as enum
  ('pending', 'confirmed', 'processing', 'shipped', 'ready_for_pickup', 'delivered', 'cancelled', 'returned');
create type public.payment_status as enum ('unpaid', 'pending', 'paid', 'failed', 'refunded');
create type public.payment_method as enum ('cash_on_delivery', 'pay_at_pickup', 'bank_transfer', 'maib_card');
create type public.delivery_method as enum ('courier', 'pickup');
create type public.discount_type as enum ('percent', 'fixed', 'free_shipping');
create type public.review_status as enum ('pending', 'approved', 'rejected');
create type public.media_type as enum ('image', 'video');

-- Text in Romanian, Russian and English. Romanian is required; the site falls back to it.
create domain public.i18n_text as jsonb
  check (value is null or (jsonb_typeof(value) = 'object' and coalesce(value ->> 'ro', '') <> ''));

-- ---------------------------------------------------------------------------
-- People
-- ---------------------------------------------------------------------------
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email text not null,
  full_name text not null default '' check (length(full_name) <= 120),
  phone text not null default '' check (length(phone) <= 32),
  locale text not null default 'ro' check (locale in ('ro', 'ru', 'en')),
  role public.app_role not null default 'customer',
  created_at timestamptz not null default now()
);

create table public.addresses (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  full_name text not null check (length(full_name) between 2 and 120),
  phone text not null check (length(phone) between 6 and 32),
  region text not null,
  city text not null check (length(city) between 1 and 120),
  street text not null check (length(street) between 3 and 200),
  postal_code text not null default '' check (length(postal_code) <= 12),
  is_default boolean not null default false,
  created_at timestamptz not null default now()
);
create index addresses_user_idx on public.addresses (user_id);

-- ---------------------------------------------------------------------------
-- Catalogue
-- ---------------------------------------------------------------------------
create table public.brands (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  name text not null check (length(name) between 1 and 80),
  sort int not null default 0
);

create table public.categories (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  kind public.product_kind not null,
  name public.i18n_text not null,
  description public.i18n_text,
  image_url text,
  sort int not null default 0,
  is_active boolean not null default true
);

create table public.products (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  name public.i18n_text not null,
  brand_id uuid references public.brands (id) on delete set null,
  category_id uuid not null references public.categories (id) on delete restrict,
  status public.product_status not null default 'draft',
  price numeric(12, 2) not null check (price > 0),
  compare_at_price numeric(12, 2),
  summary public.i18n_text,
  description public.i18n_text,
  -- Specifications. NULL always means "not published by the manufacturer", never zero.
  motor_layout public.motor_layout,
  motor_power_w int check (motor_power_w > 0),
  peak_power_w int check (peak_power_w > 0),
  battery_v numeric(5, 1) check (battery_v > 0),
  battery_ah numeric(5, 1) check (battery_ah > 0),
  battery_wh int check (battery_wh > 0),
  range_km int check (range_km > 0),
  top_speed_kmh int check (top_speed_kmh > 0),
  charge_time_h numeric(4, 1) check (charge_time_h > 0),
  suspension public.suspension_kind,
  brakes public.brake_kind[] not null default '{}',
  tire_size_in numeric(4, 1) check (tire_size_in > 0),
  weight_kg numeric(6, 2) check (weight_kg > 0),
  max_load_kg int check (max_load_kg > 0),
  water_rating text check (length(water_rating) <= 12),
  is_foldable boolean,
  removable_battery boolean,
  extra_specs jsonb not null default '[]' check (jsonb_typeof(extra_specs) = 'array'),
  spec_source_url text check (spec_source_url ~ '^https://'),
  warranty_months int check (warranty_months between 0 and 120),
  shipping_weight_kg numeric(6, 2) check (shipping_weight_kg > 0),
  is_featured boolean not null default false,
  is_staff_pick boolean not null default false,
  is_demo boolean not null default false,
  rating_avg numeric(3, 2),
  rating_count int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint products_compare_price check (compare_at_price is null or compare_at_price > price)
);
create index products_category_idx on public.products (category_id);
create index products_brand_idx on public.products (brand_id);
create index products_status_idx on public.products (status);

create table public.product_variants (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products (id) on delete cascade,
  sku text not null unique check (length(sku) between 2 and 64),
  title public.i18n_text,
  image_url text check (image_url ~ '^(/|https://|http://(127\.0\.0\.1|localhost))'),
  price numeric(12, 2) check (price > 0),
  stock int not null default 0 check (stock >= 0),
  low_stock_threshold int not null default 2 check (low_stock_threshold >= 0),
  is_active boolean not null default true,
  sort int not null default 0
);
create index product_variants_product_idx on public.product_variants (product_id);

create table public.product_media (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products (id) on delete cascade,
  type public.media_type not null default 'image',
  url text not null check (url ~ '^(/|https://|http://(127\.0\.0\.1|localhost))'),
  poster_url text,
  alt public.i18n_text,
  -- contain: product on white, shown whole. cover: photograph that fills the frame.
  fit text not null default 'contain' check (fit in ('contain', 'cover')),
  -- Where the photo came from, so the owner can check the right to use it.
  source_url text check (source_url ~ '^https://'),
  sort int not null default 0
);
create index product_media_product_idx on public.product_media (product_id, sort);

-- An accessory or part fits either one vehicle or every vehicle of a kind.
create table public.compatibility (
  id uuid primary key default gen_random_uuid(),
  accessory_id uuid not null references public.products (id) on delete cascade,
  vehicle_id uuid references public.products (id) on delete cascade,
  vehicle_kind public.product_kind,
  constraint compatibility_one_target check (num_nonnulls(vehicle_id, vehicle_kind) = 1),
  unique nulls not distinct (accessory_id, vehicle_id, vehicle_kind)
);
create index compatibility_vehicle_idx on public.compatibility (vehicle_id);

-- ---------------------------------------------------------------------------
-- Selling
-- ---------------------------------------------------------------------------
create table public.discounts (
  id uuid primary key default gen_random_uuid(),
  code text not null unique check (code = upper(code) and code ~ '^[A-Z0-9_-]{3,32}$'),
  description text not null default '',
  type public.discount_type not null,
  value numeric(12, 2) not null default 0 check (value >= 0),
  min_subtotal numeric(12, 2) not null default 0 check (min_subtotal >= 0),
  category_id uuid references public.categories (id) on delete cascade,
  starts_at timestamptz,
  ends_at timestamptz,
  usage_limit int check (usage_limit > 0),
  per_customer_limit int check (per_customer_limit > 0),
  times_used int not null default 0,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  constraint discounts_value check (
    (type = 'percent' and value > 0 and value <= 100) or (type = 'fixed' and value > 0) or type = 'free_shipping'
  ),
  constraint discounts_window check (starts_at is null or ends_at is null or ends_at > starts_at)
);

create table public.shipping_zones (
  id uuid primary key default gen_random_uuid(),
  name public.i18n_text not null,
  regions text[] not null default '{}',
  base_price numeric(12, 2) not null check (base_price >= 0),
  included_kg numeric(6, 2) not null default 5 check (included_kg >= 0),
  price_per_extra_kg numeric(12, 2) not null default 0 check (price_per_extra_kg >= 0),
  free_over numeric(12, 2) check (free_over > 0),
  eta_min_days int not null default 1 check (eta_min_days >= 0),
  eta_max_days int not null default 3,
  cod_allowed boolean not null default true,
  is_active boolean not null default true,
  sort int not null default 0,
  constraint shipping_zones_eta check (eta_max_days >= eta_min_days)
);

create sequence public.order_number_seq start 100001;

create table public.orders (
  id uuid primary key default gen_random_uuid(),
  number text not null unique default 'C' || nextval('public.order_number_seq'),
  access_token text not null unique default encode(extensions.gen_random_bytes(24), 'hex'),
  idempotency_key uuid not null unique,
  user_id uuid references auth.users (id) on delete set null,
  email text not null,
  phone text not null,
  full_name text not null,
  locale text not null default 'ro' check (locale in ('ro', 'ru', 'en')),
  status public.order_status not null default 'pending',
  payment_method public.payment_method not null,
  payment_status public.payment_status not null default 'unpaid',
  delivery_method public.delivery_method not null,
  region text,
  city text,
  street text,
  postal_code text,
  customer_note text not null default '' check (length(customer_note) <= 1000),
  subtotal numeric(12, 2) not null check (subtotal >= 0),
  discount_code text,
  discount_total numeric(12, 2) not null default 0 check (discount_total >= 0),
  shipping_total numeric(12, 2) not null default 0 check (shipping_total >= 0),
  total numeric(12, 2) not null check (total >= 0),
  display_currency text not null default 'MDL' check (display_currency in ('MDL', 'EUR')),
  eur_rate numeric(10, 4) not null check (eur_rate > 0),
  tracking_number text,
  stock_restored boolean not null default false,
  -- True when the order holds a demo product: nothing is delivered and it is left out of the sales figures.
  is_demo boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint orders_address check (
    delivery_method = 'pickup' or (region is not null and city is not null and street is not null)
  )
);
create index orders_user_idx on public.orders (user_id);
create index orders_created_idx on public.orders (created_at desc);
create index orders_status_idx on public.orders (status);
create index orders_email_idx on public.orders (lower(email));

create table public.order_items (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders (id) on delete cascade,
  product_id uuid references public.products (id) on delete set null,
  variant_id uuid references public.product_variants (id) on delete set null,
  sku text not null,
  name public.i18n_text not null,
  variant_title public.i18n_text,
  image_url text,
  unit_price numeric(12, 2) not null check (unit_price >= 0),
  quantity int not null check (quantity > 0),
  line_total numeric(12, 2) not null check (line_total >= 0),
  is_demo boolean not null default false
);
create index order_items_order_idx on public.order_items (order_id);
create index order_items_product_idx on public.order_items (product_id);

create table public.order_events (
  id bigint generated always as identity primary key,
  order_id uuid not null references public.orders (id) on delete cascade,
  status public.order_status,
  note text not null default '' check (length(note) <= 1000),
  is_public boolean not null default true,
  actor_id uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now()
);
create index order_events_order_idx on public.order_events (order_id, created_at);

create table public.payments (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders (id) on delete cascade,
  method public.payment_method not null,
  status public.payment_status not null,
  amount numeric(12, 2) not null check (amount > 0),
  currency text not null default 'MDL' check (currency in ('MDL', 'EUR')),
  provider_ref text unique,
  note text not null default '' check (length(note) <= 500),
  actor_id uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index payments_order_idx on public.payments (order_id);

create table public.inventory_movements (
  id bigint generated always as identity primary key,
  variant_id uuid not null references public.product_variants (id) on delete cascade,
  delta int not null check (delta <> 0),
  stock_after int not null,
  reason text not null check (length(reason) between 1 and 200),
  order_id uuid references public.orders (id) on delete set null,
  actor_id uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now()
);
create index inventory_movements_variant_idx on public.inventory_movements (variant_id, created_at desc);

create table public.reviews (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products (id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  author_name text not null default '',
  rating int not null check (rating between 1 and 5),
  title text not null default '' check (length(title) <= 120),
  body text not null check (length(body) between 10 and 4000),
  status public.review_status not null default 'pending',
  admin_reply text not null default '' check (length(admin_reply) <= 2000),
  created_at timestamptz not null default now(),
  unique (product_id, user_id)
);
create index reviews_product_idx on public.reviews (product_id, status);

create table public.wishlist_items (
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  product_id uuid not null references public.products (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, product_id)
);

-- ---------------------------------------------------------------------------
-- Website content
-- ---------------------------------------------------------------------------
create table public.store_settings (
  key text primary key,
  value jsonb not null,
  is_public boolean not null default true,
  updated_at timestamptz not null default now()
);

create table public.content_pages (
  slug text primary key check (slug ~ '^[a-z0-9-]+$'),
  title public.i18n_text not null,
  body public.i18n_text not null,
  updated_at timestamptz not null default now()
);

create table public.faq_items (
  id uuid primary key default gen_random_uuid(),
  question public.i18n_text not null,
  answer public.i18n_text not null,
  sort int not null default 0,
  is_active boolean not null default true
);

create table public.contact_messages (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 2 and 120),
  email text not null check (length(email) <= 254),
  phone text not null default '' check (length(phone) <= 32),
  message text not null check (length(message) between 5 and 4000),
  is_handled boolean not null default false,
  created_at timestamptz not null default now()
);

create table public.rate_limits (
  key text not null,
  window_start timestamptz not null,
  hits int not null default 1,
  primary key (key, window_start)
);
