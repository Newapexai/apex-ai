-- Business rules. Prices, stock, discounts and shipping are decided here and nowhere else:
-- the cart page and the final order both go through quote_cart().

-- ---------------------------------------------------------------------------
-- Roles
-- ---------------------------------------------------------------------------
create function public.is_staff() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.profiles where id = (select auth.uid()) and role in ('staff', 'admin'));
$$;

create function public.is_admin() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.profiles where id = (select auth.uid()) and role = 'admin');
$$;

create function public.set_user_role(p_user uuid, p_role public.app_role) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_role <> 'admin' and not exists (select 1 from public.profiles where role = 'admin' and id <> p_user) then
    raise exception 'last_admin' using errcode = 'P0001';
  end if;
  update public.profiles set role = p_role where id = p_user;
end $$;

-- ---------------------------------------------------------------------------
-- Accounts
-- ---------------------------------------------------------------------------
-- Guest orders join the account once the customer has proved that the e-mail address is theirs.
create function public.handle_user_change() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    insert into public.profiles (id, email, full_name, locale)
    values (
      new.id, coalesce(new.email, ''),
      left(coalesce(new.raw_user_meta_data ->> 'full_name', ''), 120),
      case when new.raw_user_meta_data ->> 'locale' in ('ro', 'ru', 'en') then new.raw_user_meta_data ->> 'locale' else 'ro' end
    );
  elsif new.email is distinct from old.email then
    update public.profiles set email = coalesce(new.email, '') where id = new.id;
  end if;
  if new.email_confirmed_at is not null
     and (tg_op = 'INSERT' or old.email_confirmed_at is null or new.email is distinct from old.email) then
    update public.orders set user_id = new.id where user_id is null and lower(email) = lower(new.email);
  end if;
  return new;
end $$;

create trigger on_auth_user_change after insert or update of email, email_confirmed_at on auth.users
  for each row execute function public.handle_user_change();

-- ---------------------------------------------------------------------------
-- Housekeeping triggers
-- ---------------------------------------------------------------------------
create function public.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin new.updated_at := now(); return new; end $$;

create trigger products_touch before update on public.products for each row execute function public.touch_updated_at();
create trigger orders_touch before update on public.orders for each row execute function public.touch_updated_at();
create trigger payments_touch before update on public.payments for each row execute function public.touch_updated_at();
create trigger settings_touch before update on public.store_settings for each row execute function public.touch_updated_at();
create trigger pages_touch before update on public.content_pages for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------------
-- Reviews: only a customer with a delivered order can write one
-- ---------------------------------------------------------------------------
create function public.has_received(p_product uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.orders o join public.order_items i on i.order_id = o.id
    where o.user_id = (select auth.uid()) and o.status = 'delivered' and not o.is_demo and i.product_id = p_product
  );
$$;

create function public.review_defaults() returns trigger
language plpgsql security definer set search_path = '' as $$
declare v_name text;
begin
  select trim(full_name) into v_name from public.profiles where id = new.user_id;
  -- "Ana Popescu" is shown as "Ana P."
  new.author_name := case
    when coalesce(v_name, '') = '' then ''
    when position(' ' in v_name) = 0 then v_name
    else split_part(v_name, ' ', 1) || ' ' || left(regexp_replace(v_name, '^.*\s', ''), 1) || '.'
  end;
  return new;
end $$;
create trigger reviews_defaults before insert on public.reviews for each row execute function public.review_defaults();

create function public.refresh_rating() returns trigger
language plpgsql security definer set search_path = '' as $$
declare v_product uuid := coalesce(new.product_id, old.product_id);
begin
  update public.products p set
    rating_avg = s.average, rating_count = s.amount
  from (select round(avg(rating), 2) as average, count(*)::int as amount
        from public.reviews where product_id = v_product and status = 'approved') s
  where p.id = v_product;
  return null;
end $$;
create trigger reviews_rating after insert or update or delete on public.reviews
  for each row execute function public.refresh_rating();

-- ---------------------------------------------------------------------------
-- Pricing
-- ---------------------------------------------------------------------------
create function public.setting(p_key text, p_field text) returns jsonb
language sql stable security definer set search_path = '' as $$
  select value -> p_field from public.store_settings where key = p_key;
$$;

create function public.quote_cart(
  p_items jsonb,
  p_delivery public.delivery_method default null,
  p_region text default null,
  p_code text default null,
  p_email text default null
) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_lines jsonb;
  v_subtotal numeric(12, 2);
  v_weight numeric;
  v_has_demo boolean;
  v_has_issue boolean;
  v_discount public.discounts%rowtype;
  v_eligible numeric(12, 2);
  v_discount_total numeric(12, 2) := 0;
  v_discount_error text;
  v_free_shipping boolean := false;
  v_zone public.shipping_zones%rowtype;
  v_shipping numeric(12, 2);
  v_shipping_json jsonb;
  v_demo_checkout boolean := coalesce((public.setting('commerce', 'demo_checkout'))::boolean, false);
  v_code text := nullif(upper(trim(coalesce(p_code, ''))), '');
begin
  if jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) > 50 then
    raise exception 'invalid_items' using errcode = 'P0001';
  end if;

  with wanted as (
    select (e.value ->> 'variant_id')::uuid as variant_id,
           least(greatest(sum((e.value ->> 'quantity')::int), 1), 99)::int as quantity,
           min(e.ordinality) as position
    from jsonb_array_elements(p_items) with ordinality e
    group by 1
  ), priced as (
    select w.position, w.variant_id, w.quantity, p.id as product_id, p.slug, p.name, p.is_demo, c.id as category_id,
           v.sku, v.title, coalesce(v.stock, 0) as stock,
           coalesce(v.price, p.price) as unit_price,
           case when v.price is null then p.compare_at_price end as compare_at_price,
           coalesce(p.shipping_weight_kg, p.weight_kg, 1) as weight,
           coalesce(v.image_url, (select m.url from public.product_media m where m.product_id = p.id and m.type = 'image'
            order by m.sort, m.id limit 1)) as image_url,
           case
             when v.id is null or not v.is_active or p.status <> 'active' or not c.is_active then 'unavailable'
             when p.is_demo and not v_demo_checkout then 'demo'
             when v.stock = 0 then 'out_of_stock'
             when v.stock < w.quantity then 'insufficient_stock'
           end as issue
    from wanted w
    left join public.product_variants v on v.id = w.variant_id
    left join public.products p on p.id = v.product_id
    left join public.categories c on c.id = p.category_id
  )
  select
    coalesce(jsonb_agg(jsonb_build_object(
      'variant_id', variant_id, 'product_id', product_id, 'category_id', category_id, 'slug', slug, 'name', name,
      'variant_title', title, 'sku', sku, 'image_url', image_url, 'unit_price', unit_price,
      'compare_at_price', compare_at_price, 'quantity', quantity, 'stock', stock,
      'line_total', unit_price * quantity, 'is_demo', is_demo, 'issue', issue
    ) order by position), '[]'),
    coalesce(sum(unit_price * quantity) filter (where issue is null), 0),
    coalesce(sum(weight * quantity) filter (where issue is null), 0),
    coalesce(bool_or(is_demo), false),
    coalesce(bool_or(issue is not null), false)
  into v_lines, v_subtotal, v_weight, v_has_demo, v_has_issue
  from priced;

  -- Discount code
  if v_code is not null then
    select * into v_discount from public.discounts where code = v_code and is_active;
    if not found then v_discount_error := 'not_found';
    elsif v_discount.starts_at > now() then v_discount_error := 'not_started';
    elsif v_discount.ends_at <= now() then v_discount_error := 'expired';
    elsif v_discount.usage_limit is not null and v_discount.times_used >= v_discount.usage_limit then v_discount_error := 'used_up';
    elsif v_discount.per_customer_limit is not null and p_email is not null and (
      select count(*) from public.orders
      where discount_code = v_code and lower(email) = lower(p_email) and status <> 'cancelled'
    ) >= v_discount.per_customer_limit then v_discount_error := 'already_used';
    else
      select coalesce(sum((l ->> 'line_total')::numeric), 0) into v_eligible
      from jsonb_array_elements(v_lines) l
      where l ->> 'issue' is null
        and (v_discount.category_id is null or (l ->> 'category_id')::uuid = v_discount.category_id);
      if v_eligible = 0 then v_discount_error := 'not_applicable';
      elsif v_subtotal < v_discount.min_subtotal then v_discount_error := 'min_subtotal';
      elsif v_discount.type = 'percent' then v_discount_total := round(v_eligible * v_discount.value / 100, 2);
      elsif v_discount.type = 'fixed' then v_discount_total := least(v_discount.value, v_eligible);
      else v_free_shipping := true;
      end if;
    end if;
  end if;

  -- Delivery
  if p_delivery = 'pickup' then
    v_shipping := 0;
    v_shipping_json := jsonb_build_object('method', 'pickup', 'price', 0, 'cod_allowed', true);
  elsif p_delivery = 'courier' and p_region is not null then
    select * into v_zone from public.shipping_zones where is_active and p_region = any (regions) order by sort limit 1;
    if found then
      v_shipping := round(v_zone.base_price + greatest(ceil(v_weight - v_zone.included_kg), 0) * v_zone.price_per_extra_kg, 2);
      if v_free_shipping or (v_zone.free_over is not null and v_subtotal - v_discount_total >= v_zone.free_over) then
        v_shipping := 0;
      end if;
      v_shipping_json := jsonb_build_object(
        'method', 'courier', 'price', v_shipping, 'zone', v_zone.name, 'eta_min_days', v_zone.eta_min_days,
        'eta_max_days', v_zone.eta_max_days, 'free_over', v_zone.free_over, 'cod_allowed', v_zone.cod_allowed);
    else
      v_shipping_json := jsonb_build_object('method', 'courier', 'price', null, 'error', 'no_zone');
    end if;
  end if;

  return jsonb_build_object(
    'lines', v_lines,
    'subtotal', v_subtotal,
    'weight_kg', v_weight,
    'discount', case when v_code is null then null else jsonb_build_object(
      'code', v_code, 'type', v_discount.type, 'value', v_discount.value, 'amount', v_discount_total,
      'min_subtotal', v_discount.min_subtotal, 'error', v_discount_error) end,
    'discount_total', v_discount_total,
    'shipping', v_shipping_json,
    'shipping_total', v_shipping,
    'total', v_subtotal - v_discount_total + coalesce(v_shipping, 0),
    'has_demo', v_has_demo,
    'has_issue', v_has_issue or jsonb_array_length(v_lines) = 0
  );
end $$;

-- ---------------------------------------------------------------------------
-- Stock
-- ---------------------------------------------------------------------------
create function public.move_stock(p_variant uuid, p_delta int, p_reason text, p_order uuid default null) returns int
language plpgsql security definer set search_path = '' as $$
declare v_after int;
begin
  update public.product_variants set stock = stock + p_delta where id = p_variant returning stock into v_after;
  if not found then raise exception 'variant_not_found' using errcode = 'P0001'; end if;
  insert into public.inventory_movements (variant_id, delta, stock_after, reason, order_id, actor_id)
  values (p_variant, p_delta, v_after, p_reason, p_order, (select auth.uid()));
  return v_after;
end $$;

create function public.adjust_stock(p_variant uuid, p_delta int, p_reason text) returns int
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_staff() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_delta = 0 or trim(coalesce(p_reason, '')) = '' then raise exception 'invalid' using errcode = 'P0001'; end if;
  begin
    return public.move_stock(p_variant, p_delta, trim(p_reason));
  exception when check_violation then
    raise exception 'negative_stock' using errcode = 'P0001';
  end;
end $$;

-- ---------------------------------------------------------------------------
-- Orders
-- ---------------------------------------------------------------------------
-- Called by the server only (service role), after input checks and rate limiting.
create function public.place_order(p jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  v_key uuid := (p ->> 'idempotency_key')::uuid;
  v_order public.orders%rowtype;
  v_quote jsonb;
  v_line jsonb;
  v_method public.payment_method := (p ->> 'payment_method')::public.payment_method;
  v_delivery public.delivery_method := (p ->> 'delivery_method')::public.delivery_method;
  v_commerce jsonb;
  v_cod_max numeric;
begin
  select * into v_order from public.orders where idempotency_key = v_key;
  if found then
    return jsonb_build_object('id', v_order.id, 'number', v_order.number, 'token', v_order.access_token, 'repeated', true);
  end if;

  -- Lock in a fixed order so two buyers of the last item cannot both get it, and cannot deadlock.
  perform 1 from public.product_variants
  where id in (select (e ->> 'variant_id')::uuid from jsonb_array_elements(p -> 'items') e)
  order by id for update;
  if nullif(trim(p ->> 'discount_code'), '') is not null then
    perform 1 from public.discounts where code = upper(trim(p ->> 'discount_code')) for update;
  end if;

  v_quote := public.quote_cart(p -> 'items', v_delivery, p ->> 'region', p ->> 'discount_code', p ->> 'email');

  if (v_quote ->> 'has_issue')::boolean then
    return jsonb_build_object('error', 'items_changed', 'quote', v_quote);
  end if;
  if v_quote -> 'discount' ->> 'error' is not null then
    return jsonb_build_object('error', 'discount_invalid', 'quote', v_quote);
  end if;
  if v_quote ->> 'shipping_total' is null then
    return jsonb_build_object('error', 'no_shipping', 'quote', v_quote);
  end if;
  if (v_quote ->> 'total')::numeric is distinct from (p ->> 'expected_total')::numeric then
    return jsonb_build_object('error', 'price_changed', 'quote', v_quote);
  end if;

  select value into v_commerce from public.store_settings where key = 'commerce';
  v_cod_max := (v_commerce ->> 'cod_max_mdl')::numeric;
  if (v_delivery = 'pickup' and not coalesce((v_commerce ->> 'pickup_enabled')::boolean, false))
     or (v_method = 'pay_at_pickup' and v_delivery <> 'pickup')
     or (v_method = 'bank_transfer' and not coalesce((v_commerce ->> 'bank_transfer_enabled')::boolean, false))
     or (v_method = 'maib_card' and not coalesce((v_commerce ->> 'maib_enabled')::boolean, false))
     or (v_method = 'cash_on_delivery' and (
          v_delivery <> 'courier'
          or not coalesce((v_commerce ->> 'cod_enabled')::boolean, false)
          or not coalesce((v_quote -> 'shipping' ->> 'cod_allowed')::boolean, false)
          or (v_cod_max is not null and (v_quote ->> 'total')::numeric > v_cod_max)))
  then
    return jsonb_build_object('error', 'payment_not_allowed', 'quote', v_quote);
  end if;

  insert into public.orders (
    idempotency_key, user_id, email, phone, full_name, locale, payment_method, delivery_method, region, city, street,
    postal_code, customer_note, subtotal, discount_code, discount_total, shipping_total, total, display_currency, eur_rate, is_demo
  ) values (
    v_key,
    -- A guest order goes to the account with the same confirmed address, if there is one.
    coalesce((p ->> 'user_id')::uuid, (
      select u.id from auth.users u where lower(u.email) = lower(trim(p ->> 'email')) and u.email_confirmed_at is not null limit 1)),
    trim(p ->> 'email'), trim(p ->> 'phone'), trim(p ->> 'full_name'), p ->> 'locale',
    v_method, v_delivery, p ->> 'region', p ->> 'city', p ->> 'street', p ->> 'postal_code', coalesce(p ->> 'note', ''),
    (v_quote ->> 'subtotal')::numeric, v_quote -> 'discount' ->> 'code', (v_quote ->> 'discount_total')::numeric,
    (v_quote ->> 'shipping_total')::numeric, (v_quote ->> 'total')::numeric, coalesce(p ->> 'currency', 'MDL'),
    (v_commerce ->> 'eur_rate')::numeric, (v_quote ->> 'has_demo')::boolean
  ) returning * into v_order;

  for v_line in select * from jsonb_array_elements(v_quote -> 'lines') loop
    insert into public.order_items (
      order_id, product_id, variant_id, sku, name, variant_title, image_url, unit_price, quantity, line_total, is_demo
    ) values (
      v_order.id, (v_line ->> 'product_id')::uuid, (v_line ->> 'variant_id')::uuid, v_line ->> 'sku', v_line -> 'name',
      nullif(v_line -> 'variant_title', 'null'), v_line ->> 'image_url', (v_line ->> 'unit_price')::numeric,
      (v_line ->> 'quantity')::int, (v_line ->> 'line_total')::numeric, (v_line ->> 'is_demo')::boolean
    );
    perform public.move_stock((v_line ->> 'variant_id')::uuid, -(v_line ->> 'quantity')::int, 'order', v_order.id);
  end loop;

  if v_order.discount_code is not null then
    update public.discounts set times_used = times_used + 1 where code = v_order.discount_code;
  end if;
  insert into public.order_events (order_id, status) values (v_order.id, 'pending');

  return jsonb_build_object('id', v_order.id, 'number', v_order.number, 'token', v_order.access_token, 'repeated', false);
end $$;

create function public.apply_order_status(
  p_order uuid, p_status public.order_status, p_note text, p_public boolean, p_tracking text
) returns void
language plpgsql security definer set search_path = '' as $$
declare v_order public.orders%rowtype; v_item record;
begin
  select * into v_order from public.orders where id = p_order for update;
  if not found then raise exception 'order_not_found' using errcode = 'P0001'; end if;
  if v_order.status in ('cancelled', 'returned') and p_status <> v_order.status then
    raise exception 'order_closed' using errcode = 'P0001';
  end if;
  if p_status = 'returned' and v_order.status <> 'delivered' and v_order.status <> 'returned' then
    raise exception 'not_delivered' using errcode = 'P0001';
  end if;

  if p_status in ('cancelled', 'returned') and not v_order.stock_restored then
    for v_item in select variant_id, quantity from public.order_items where order_id = p_order and variant_id is not null loop
      perform public.move_stock(v_item.variant_id, v_item.quantity, p_status::text, p_order);
    end loop;
    if p_status = 'cancelled' and v_order.discount_code is not null then
      update public.discounts set times_used = greatest(times_used - 1, 0) where code = v_order.discount_code;
    end if;
  end if;

  update public.orders set
    status = p_status,
    tracking_number = coalesce(nullif(trim(p_tracking), ''), tracking_number),
    stock_restored = stock_restored or p_status in ('cancelled', 'returned')
  where id = p_order;

  if p_status <> v_order.status or trim(coalesce(p_note, '')) <> '' then
    insert into public.order_events (order_id, status, note, is_public, actor_id)
    values (p_order, case when p_status <> v_order.status then p_status end, trim(coalesce(p_note, '')), p_public, (select auth.uid()));
  end if;
end $$;

create function public.set_order_status(
  p_order uuid, p_status public.order_status, p_note text default '', p_public boolean default true, p_tracking text default null
) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_staff() then raise exception 'forbidden' using errcode = '42501'; end if;
  perform public.apply_order_status(p_order, p_status, p_note, p_public, p_tracking);
end $$;

-- A customer can cancel until the shop has confirmed the order or any money has moved.
create function public.cancel_my_order(p_order uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not exists (
    select 1 from public.orders where id = p_order and user_id = (select auth.uid())
      and status = 'pending' and payment_status in ('unpaid', 'failed')
  ) then raise exception 'cannot_cancel' using errcode = 'P0001'; end if;
  perform public.apply_order_status(p_order, 'cancelled', '', true, null);
end $$;

-- Staff record money that arrived outside the site: cash, bank transfer, refund.
create function public.record_payment(
  p_order uuid, p_method public.payment_method, p_status public.payment_status, p_amount numeric, p_note text default ''
) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_staff() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_status not in ('paid', 'refunded') then raise exception 'invalid' using errcode = 'P0001'; end if;
  insert into public.payments (order_id, method, status, amount, note, actor_id)
  values (p_order, p_method, p_status, p_amount, coalesce(p_note, ''), (select auth.uid()));
  update public.orders set payment_status = p_status where id = p_order;
end $$;

-- Result of an online payment, called by the server after it has checked it with the bank.
create function public.settle_online_payment(
  p_provider_ref text, p_status public.payment_status, p_amount numeric, p_currency text
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_payment public.payments%rowtype;
begin
  select * into v_payment from public.payments where provider_ref = p_provider_ref for update;
  if not found then return jsonb_build_object('error', 'unknown_payment'); end if;
  if v_payment.status in ('paid', 'refunded') then
    return jsonb_build_object('order_id', v_payment.order_id, 'status', v_payment.status, 'changed', false);
  end if;
  if p_status = 'paid' and (p_amount is distinct from v_payment.amount or p_currency is distinct from v_payment.currency) then
    return jsonb_build_object('error', 'amount_mismatch');
  end if;
  update public.payments set status = p_status where id = v_payment.id;
  update public.orders set payment_status = p_status where id = v_payment.order_id and payment_status not in ('paid', 'refunded');
  return jsonb_build_object('order_id', v_payment.order_id, 'status', p_status, 'changed', p_status is distinct from v_payment.status);
end $$;

-- ---------------------------------------------------------------------------
-- Lists and figures
-- ---------------------------------------------------------------------------
-- Best sellers come from real orders. The list stays empty until there are some.
create function public.best_sellers(p_limit int default 8) returns table (product_id uuid, units bigint)
language sql stable security definer set search_path = '' as $$
  select i.product_id, sum(i.quantity) as units
  from public.order_items i
  join public.orders o on o.id = i.order_id
  join public.products p on p.id = i.product_id
  where not o.is_demo and o.status not in ('cancelled', 'returned') and o.created_at > now() - interval '180 days'
    and p.status = 'active'
  group by i.product_id order by units desc, i.product_id limit least(p_limit, 24);
$$;

create function public.sales_overview(p_from date, p_to date, p_include_demo boolean default false) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare v_result jsonb;
begin
  if not public.is_staff() then raise exception 'forbidden' using errcode = '42501'; end if;
  with period as (
    select o.*, (o.created_at at time zone 'Europe/Chisinau')::date as day
    from public.orders o
    where (o.created_at at time zone 'Europe/Chisinau')::date between p_from and p_to
      and (p_include_demo or not o.is_demo)
  ), sold as (
    select * from period where status not in ('cancelled', 'returned')
  ), lines as (
    select i.*, c.kind from sold s join public.order_items i on i.order_id = s.id
    left join public.products p on p.id = i.product_id left join public.categories c on c.id = p.category_id
  )
  select jsonb_build_object(
    'revenue', (select coalesce(sum(total), 0) from sold),
    'paid', (select coalesce(sum(total), 0) from sold where payment_status = 'paid'),
    'orders', (select count(*) from sold),
    'units', (select coalesce(sum(quantity), 0) from lines),
    'cancelled', (select count(*) from period where status in ('cancelled', 'returned')),
    'days', (select jsonb_agg(jsonb_build_object('day', d::date, 'revenue', coalesce(r.revenue, 0), 'orders', coalesce(r.orders, 0)) order by d)
             from generate_series(p_from, p_to, interval '1 day') d
             left join (select day, sum(total) as revenue, count(*) as orders from sold group by day) r on r.day = d::date),
    'by_kind', (select coalesce(jsonb_agg(jsonb_build_object('kind', kind, 'revenue', revenue) order by revenue desc), '[]')
                from (select kind, sum(line_total) as revenue from lines group by kind) k),
    'by_payment', (select coalesce(jsonb_agg(jsonb_build_object('method', payment_method, 'orders', n) order by n desc), '[]')
                   from (select payment_method, count(*) as n from sold group by payment_method) m),
    'top_products', (select coalesce(jsonb_agg(jsonb_build_object('product_id', product_id, 'name', name, 'units', units, 'revenue', revenue)
                                               order by revenue desc), '[]')
                     from (select product_id, (array_agg(name))[1] as name, sum(quantity) as units, sum(line_total) as revenue
                           from lines group by product_id, sku order by 4 desc limit 8) t)
  ) into v_result;
  return v_result;
end $$;

-- Accounts and guests in one list, joined by e-mail address.
create function public.customer_list(p_search text default '', p_limit int default 100) returns table (
  user_id uuid, email text, full_name text, phone text, role public.app_role, orders bigint, spent numeric, last_order timestamptz
)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.is_staff() then raise exception 'forbidden' using errcode = '42501'; end if;
  return query
  with bought as (
    select lower(o.email) as mail, (array_agg(o.full_name order by o.created_at desc))[1] as name,
      (array_agg(o.phone order by o.created_at desc))[1] as tel, count(*) filter (where not o.is_demo) as n,
      coalesce(sum(o.total) filter (where o.payment_status = 'paid' and not o.is_demo), 0) as paid, max(o.created_at) as latest
    from public.orders o group by lower(o.email)
  )
  select p.id, coalesce(p.email, b.mail), coalesce(nullif(p.full_name, ''), b.name, ''), coalesce(nullif(p.phone, ''), b.tel, ''),
    p.role, coalesce(b.n, 0), coalesce(b.paid, 0), b.latest
  from public.profiles p full join bought b on b.mail = lower(p.email)
  where trim(coalesce(p_search, '')) = ''
     or strpos(lower(concat_ws(' ', p.email, b.mail, p.full_name, b.name, p.phone, b.tel)), lower(trim(p_search))) > 0
  order by b.latest desc nulls last, p.created_at desc limit least(p_limit, 500);
end $$;

-- Saves a product with its versions, pictures and compatibility in one transaction. Runs with the caller's own rights,
-- so the access rules in 20261226100200_security.sql apply to every statement.
create function public.save_product(p jsonb) returns uuid
language plpgsql security invoker set search_path = '' as $$
declare
  r public.products%rowtype := jsonb_populate_record(null::public.products, p);
  v jsonb;
  v_variant uuid;
  v_sort int := 0;
begin
  if not public.is_staff() then raise exception 'forbidden' using errcode = '42501'; end if;
  if jsonb_array_length(coalesce(p -> 'variants', '[]')) = 0 then raise exception 'no_variants' using errcode = 'P0001'; end if;
  if r.id is null then
    insert into public.products (slug, name, brand_id, category_id, status, price, compare_at_price, summary, description, motor_layout,
      motor_power_w, peak_power_w, battery_v, battery_ah, battery_wh, range_km, top_speed_kmh, charge_time_h, suspension, brakes,
      tire_size_in, weight_kg, max_load_kg, water_rating, is_foldable, removable_battery, extra_specs, spec_source_url, warranty_months,
      shipping_weight_kg, is_featured, is_staff_pick, is_demo)
    values (r.slug, r.name, r.brand_id, r.category_id, r.status, r.price, r.compare_at_price, r.summary, r.description, r.motor_layout,
      r.motor_power_w, r.peak_power_w, r.battery_v, r.battery_ah, r.battery_wh, r.range_km, r.top_speed_kmh, r.charge_time_h, r.suspension,
      r.brakes, r.tire_size_in, r.weight_kg, r.max_load_kg, r.water_rating, r.is_foldable, r.removable_battery, r.extra_specs,
      r.spec_source_url, r.warranty_months, r.shipping_weight_kg, r.is_featured, r.is_staff_pick, r.is_demo)
    returning id into r.id;
  else
    update public.products set
      slug = r.slug, name = r.name, brand_id = r.brand_id, category_id = r.category_id, status = r.status, price = r.price,
      compare_at_price = r.compare_at_price, summary = r.summary, description = r.description, motor_layout = r.motor_layout,
      motor_power_w = r.motor_power_w, peak_power_w = r.peak_power_w, battery_v = r.battery_v, battery_ah = r.battery_ah,
      battery_wh = r.battery_wh, range_km = r.range_km, top_speed_kmh = r.top_speed_kmh, charge_time_h = r.charge_time_h,
      suspension = r.suspension, brakes = r.brakes, tire_size_in = r.tire_size_in, weight_kg = r.weight_kg, max_load_kg = r.max_load_kg,
      water_rating = r.water_rating, is_foldable = r.is_foldable, removable_battery = r.removable_battery, extra_specs = r.extra_specs,
      spec_source_url = r.spec_source_url, warranty_months = r.warranty_months, shipping_weight_kg = r.shipping_weight_kg,
      is_featured = r.is_featured, is_staff_pick = r.is_staff_pick, is_demo = r.is_demo
    where id = r.id;
    if not found then raise exception 'product_not_found' using errcode = 'P0001'; end if;
  end if;

  delete from public.product_variants where product_id = r.id and id not in (
    select (e ->> 'id')::uuid from jsonb_array_elements(p -> 'variants') e where e ->> 'id' is not null);
  for v in select * from jsonb_array_elements(p -> 'variants') loop
    v_sort := v_sort + 1;
    if v ->> 'id' is null then
      insert into public.product_variants (product_id, sku, title, image_url, price, low_stock_threshold, is_active, sort)
      values (r.id, v ->> 'sku', nullif(v -> 'title', 'null'), v ->> 'image_url', (v ->> 'price')::numeric, (v ->> 'low_stock_threshold')::int,
        (v ->> 'is_active')::boolean, v_sort) returning id into v_variant;
      if coalesce((v ->> 'stock')::int, 0) > 0 then perform public.adjust_stock(v_variant, (v ->> 'stock')::int, 'first stock'); end if;
    else
      update public.product_variants set sku = v ->> 'sku', title = nullif(v -> 'title', 'null'), image_url = v ->> 'image_url',
        price = (v ->> 'price')::numeric, low_stock_threshold = (v ->> 'low_stock_threshold')::int, is_active = (v ->> 'is_active')::boolean, sort = v_sort
      where id = (v ->> 'id')::uuid and product_id = r.id;
    end if;
  end loop;

  delete from public.product_media where product_id = r.id;
  insert into public.product_media (product_id, type, url, poster_url, alt, fit, source_url, sort)
  select r.id, (e ->> 'type')::public.media_type, e ->> 'url', e ->> 'poster_url', nullif(e -> 'alt', 'null'), e ->> 'fit', e ->> 'source_url', n
  from jsonb_array_elements(coalesce(p -> 'media', '[]')) with ordinality as m (e, n);

  delete from public.compatibility where accessory_id = r.id;
  insert into public.compatibility (accessory_id, vehicle_id)
  select r.id, value::uuid from jsonb_array_elements_text(coalesce(p -> 'fits_vehicles', '[]'));
  insert into public.compatibility (accessory_id, vehicle_kind)
  select r.id, value::public.product_kind from jsonb_array_elements_text(coalesce(p -> 'fits_kinds', '[]'));
  return r.id;
end $$;

create function public.hit_rate_limit(p_key text, p_max int, p_seconds int) returns boolean
language plpgsql security definer set search_path = '' as $$
declare v_window timestamptz := to_timestamp(floor(extract(epoch from now()) / p_seconds) * p_seconds); v_hits int;
begin
  insert into public.rate_limits as r (key, window_start) values (p_key, v_window)
  on conflict (key, window_start) do update set hits = r.hits + 1 returning hits into v_hits;
  if v_hits = 1 then delete from public.rate_limits where window_start < now() - interval '1 day'; end if;
  return v_hits <= p_max;
end $$;

-- Removes every demo product, demo order and demo discount in one step, for the day the shop opens.
create function public.remove_demo_data() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_orders int; v_products int;
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  delete from public.orders where is_demo;
  get diagnostics v_orders = row_count;
  delete from public.products where is_demo;
  get diagnostics v_products = row_count;
  delete from public.discounts where code like 'DEMO%';
  update public.store_settings set value = value || '{"demo_mode": false, "demo_checkout": false}' where key = 'commerce';
  return jsonb_build_object('orders', v_orders, 'products', v_products);
end $$;
