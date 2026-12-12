create table if not exists public.ht9_site_settings (
 id integer primary key check (id=1),
 data jsonb not null default '{}'::jsonb check (jsonb_typeof(data)='object' and pg_column_size(data)<=100000),
 updated_at timestamptz not null default now()
);
alter table public.ht9_site_settings enable row level security;
grant select on public.ht9_site_settings to anon, authenticated;
grant insert, update, delete on public.ht9_site_settings to authenticated;
create policy "public read site settings" on public.ht9_site_settings for select to anon, authenticated using (true);
create policy "admins insert site settings" on public.ht9_site_settings for insert to authenticated with check ((select public.ht9_is_admin()));
create policy "admins update site settings" on public.ht9_site_settings for update to authenticated using ((select public.ht9_is_admin())) with check ((select public.ht9_is_admin()));
create policy "admins delete site settings" on public.ht9_site_settings for delete to authenticated using ((select public.ht9_is_admin()));
