alter table public.ht9_feed_overrides add column if not exists image_url text not null default '' check (length(image_url) <= 2048 and (image_url = '' or image_url ~ '^https://'));
