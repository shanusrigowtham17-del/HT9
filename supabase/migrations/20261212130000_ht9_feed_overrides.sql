create table if not exists public.ht9_feed_overrides (
 source_url text not null check (length(source_url) between 8 and 2048 and source_url ~ '^https://'),
 source_language text not null check (source_language in ('te','hi','en')),
 headline text not null default '' check (length(headline) <= 2000),
 body text not null default '' check (length(body) <= 50000),
 original_title text not null default '' check (length(original_title) <= 2000),
 hidden boolean not null default false,
 updated_at timestamptz not null default now(),
 primary key(source_url,source_language)
);
alter table public.ht9_feed_overrides enable row level security;
grant select on public.ht9_feed_overrides to anon, authenticated;
grant insert, update, delete on public.ht9_feed_overrides to authenticated;
create policy "public can read news overrides" on public.ht9_feed_overrides for select to anon, authenticated using (true);
create policy "admins create news overrides" on public.ht9_feed_overrides for insert to authenticated with check ((select public.ht9_is_admin()));
create policy "admins update news overrides" on public.ht9_feed_overrides for update to authenticated using ((select public.ht9_is_admin())) with check ((select public.ht9_is_admin()));
create policy "admins delete news overrides" on public.ht9_feed_overrides for delete to authenticated using ((select public.ht9_is_admin()));
