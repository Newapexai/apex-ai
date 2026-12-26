-- Access rules. Everything is closed first, then opened table by table.
-- anon = a visitor, authenticated = a signed-in customer (staff are customers whose profile has a role).

revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
revoke execute on all functions in schema public from public, anon, authenticated;
alter default privileges in schema public revoke all on tables from anon, authenticated;
alter default privileges in schema public revoke execute on functions from public, anon, authenticated;

grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
grant execute on all functions in schema public to service_role;

do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t);
  end loop;
end $$;

-- Functions a browser session may call. Each one checks the caller itself.
grant execute on function public.is_staff(), public.is_admin() to anon, authenticated;
grant execute on function public.best_sellers(int) to anon, authenticated;
grant execute on function public.has_received(uuid) to authenticated;
grant execute on function public.set_user_role(uuid, public.app_role) to authenticated;
grant execute on function public.adjust_stock(uuid, int, text) to authenticated;
grant execute on function public.set_order_status(uuid, public.order_status, text, boolean, text) to authenticated;
grant execute on function public.cancel_my_order(uuid) to authenticated;
grant execute on function public.record_payment(uuid, public.payment_method, public.payment_status, numeric, text) to authenticated;
grant execute on function public.sales_overview(date, date, boolean) to authenticated;
grant execute on function public.remove_demo_data() to authenticated;
grant execute on function public.customer_list(text, int) to authenticated;
grant execute on function public.save_product(jsonb) to authenticated;

-- ---------------------------------------------------------------------------
-- Catalogue and content: visitors read what is published, staff manage everything
-- ---------------------------------------------------------------------------
grant select on public.brands, public.categories, public.products, public.product_variants, public.product_media,
  public.compatibility, public.content_pages, public.faq_items, public.shipping_zones, public.store_settings to anon, authenticated;
grant insert, update, delete on public.brands, public.categories, public.product_media, public.compatibility,
  public.content_pages, public.faq_items, public.shipping_zones, public.discounts to authenticated;
grant delete on public.products, public.product_variants to authenticated;
-- Ratings follow the reviews and stock follows the movement log, so neither can be typed in.
grant insert (slug, name, brand_id, category_id, status, price, compare_at_price, summary, description, motor_layout, motor_power_w,
  peak_power_w, battery_v, battery_ah, battery_wh, range_km, top_speed_kmh, charge_time_h, suspension, brakes, tire_size_in, weight_kg,
  max_load_kg, water_rating, is_foldable, removable_battery, extra_specs, spec_source_url, warranty_months, shipping_weight_kg,
  is_featured, is_staff_pick, is_demo),
  update (slug, name, brand_id, category_id, status, price, compare_at_price, summary, description, motor_layout, motor_power_w,
  peak_power_w, battery_v, battery_ah, battery_wh, range_km, top_speed_kmh, charge_time_h, suspension, brakes, tire_size_in, weight_kg,
  max_load_kg, water_rating, is_foldable, removable_battery, extra_specs, spec_source_url, warranty_months, shipping_weight_kg,
  is_featured, is_staff_pick, is_demo)
  on public.products to authenticated;
grant insert (product_id, sku, title, image_url, price, low_stock_threshold, is_active, sort),
  update (sku, title, image_url, price, low_stock_threshold, is_active, sort) on public.product_variants to authenticated;
grant select on public.discounts, public.inventory_movements to authenticated;
grant update on public.store_settings to authenticated;

create policy "read brands" on public.brands for select using (true);
create policy "read categories" on public.categories for select using (is_active or (select public.is_staff()));
create policy "read products" on public.products for select using (status = 'active' or (select public.is_staff()));
create policy "read variants" on public.product_variants for select using (
  (is_active and exists (select 1 from public.products p where p.id = product_id and p.status = 'active')) or (select public.is_staff()));
create policy "read media" on public.product_media for select using (
  exists (select 1 from public.products p where p.id = product_id and p.status = 'active') or (select public.is_staff()));
create policy "read compatibility" on public.compatibility for select using (true);
create policy "read pages" on public.content_pages for select using (true);
create policy "read faq" on public.faq_items for select using (is_active or (select public.is_staff()));
create policy "read zones" on public.shipping_zones for select using (is_active or (select public.is_staff()));
create policy "read settings" on public.store_settings for select using (is_public or (select public.is_staff()));
create policy "read discounts" on public.discounts for select to authenticated using ((select public.is_staff()));
create policy "read movements" on public.inventory_movements for select to authenticated using ((select public.is_staff()));

do $$
declare t text;
begin
  foreach t in array array['brands', 'categories', 'products', 'product_variants', 'product_media', 'compatibility',
                           'content_pages', 'faq_items', 'shipping_zones', 'discounts'] loop
    execute format('create policy "staff insert" on public.%I for insert to authenticated with check ((select public.is_staff()))', t);
    execute format('create policy "staff update" on public.%I for update to authenticated using ((select public.is_staff())) with check ((select public.is_staff()))', t);
    execute format('create policy "staff delete" on public.%I for delete to authenticated using ((select public.is_staff()))', t);
  end loop;
end $$;
create policy "admin update" on public.store_settings for update to authenticated
  using ((select public.is_admin())) with check ((select public.is_admin()));

-- ---------------------------------------------------------------------------
-- Customers: own rows only
-- ---------------------------------------------------------------------------
grant select on public.profiles to authenticated;
grant update (full_name, phone, locale) on public.profiles to authenticated;
create policy "own profile" on public.profiles for select to authenticated using (id = (select auth.uid()) or (select public.is_staff()));
create policy "edit own profile" on public.profiles for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

grant select, insert, update, delete on public.addresses to authenticated;
create policy "own addresses" on public.addresses for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

grant select, insert, delete on public.wishlist_items to authenticated;
create policy "own wishlist" on public.wishlist_items for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

-- Orders are written by the functions above, never directly.
grant select on public.orders, public.order_items, public.order_events, public.payments to authenticated;
create policy "own orders" on public.orders for select to authenticated
  using (user_id = (select auth.uid()) or (select public.is_staff()));
create policy "own order items" on public.order_items for select to authenticated using (
  (select public.is_staff()) or exists (select 1 from public.orders o where o.id = order_id and o.user_id = (select auth.uid())));
create policy "own order events" on public.order_events for select to authenticated using (
  (select public.is_staff())
  or (is_public and exists (select 1 from public.orders o where o.id = order_id and o.user_id = (select auth.uid()))));
create policy "staff payments" on public.payments for select to authenticated using ((select public.is_staff()));

-- Reviews: visitors never see who wrote one beyond the short name.
grant select (id, product_id, author_name, rating, title, body, status, admin_reply, created_at) on public.reviews to anon;
grant select, delete on public.reviews to authenticated;
grant insert (product_id, rating, title, body) on public.reviews to authenticated;
grant update (status, admin_reply) on public.reviews to authenticated;
create policy "read reviews" on public.reviews for select
  using (status = 'approved' or user_id = (select auth.uid()) or (select public.is_staff()));
create policy "write review" on public.reviews for insert to authenticated
  with check (user_id = (select auth.uid()) and (select public.has_received(product_id)));
create policy "moderate reviews" on public.reviews for update to authenticated
  using ((select public.is_staff())) with check ((select public.is_staff()));
create policy "delete review" on public.reviews for delete to authenticated
  using (user_id = (select auth.uid()) or (select public.is_staff()));

grant select, update (is_handled), delete on public.contact_messages to authenticated;
create policy "staff read messages" on public.contact_messages for select to authenticated using ((select public.is_staff()));
create policy "staff update messages" on public.contact_messages for update to authenticated
  using ((select public.is_staff())) with check ((select public.is_staff()));
create policy "staff delete messages" on public.contact_messages for delete to authenticated using ((select public.is_staff()));

-- rate_limits has no policy: only the server touches it.

-- ---------------------------------------------------------------------------
-- Uploaded product pictures and videos
-- ---------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('media', 'media', true, 52428800, array['image/webp', 'image/jpeg', 'image/png', 'image/avif', 'video/mp4', 'video/webm'])
on conflict (id) do nothing;
create policy "public media" on storage.objects for select using (bucket_id = 'media');
create policy "staff upload media" on storage.objects for insert to authenticated
  with check (bucket_id = 'media' and (select public.is_staff()));
create policy "staff delete media" on storage.objects for delete to authenticated
  using (bucket_id = 'media' and (select public.is_staff()));
