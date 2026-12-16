-- Lets owners edit their own creations: text, replacement package file, screenshots; and delete them.
-- Run in the Supabase SQL editor after supabase_store.sql. Safe to run again.

alter table public.creations add column if not exists images text[] not null default '{}';
alter table public.creations add column if not exists updated_at timestamptz not null default now();

-- owners may change these columns of their own rows (the row policy creations_update limits it to author_id = you).
-- NOT editable from the browser: id, author_id, slug, downloads, created_at.
revoke update on public.creations from authenticated;
grant update (title, description, category, pricing_model, price_cents, package_url, sha256_hash,
              pkg_id, pkg_version, pkg_license, pkg_kind, images, updated_at) on public.creations to authenticated;
grant delete on public.creations to authenticated;

create or replace function public.touch_creation() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists creations_touch on public.creations;
create trigger creations_touch before update on public.creations for each row execute function public.touch_creation();

-- screenshots: public bucket "previews", 2 MB each, images only
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('previews', 'previews', true, 2097152, array['image/png','image/jpeg','image/webp'])
on conflict (id) do update set public = true, file_size_limit = 2097152, allowed_mime_types = array['image/png','image/jpeg','image/webp'];

drop policy if exists previews_read   on storage.objects;
drop policy if exists previews_insert on storage.objects;
drop policy if exists previews_update on storage.objects;
drop policy if exists previews_delete on storage.objects;
create policy previews_read   on storage.objects for select using (bucket_id = 'previews');
create policy previews_insert on storage.objects for insert to authenticated with check (bucket_id = 'previews' and (storage.foldername(name))[1] = auth.uid()::text);
create policy previews_update on storage.objects for update to authenticated using (bucket_id = 'previews' and (storage.foldername(name))[1] = auth.uid()::text);
create policy previews_delete on storage.objects for delete to authenticated using (bucket_id = 'previews' and (storage.foldername(name))[1] = auth.uid()::text);

-- replacing a package file overwrites it in your own folder of "packages"
drop policy if exists packages_own_update on storage.objects;
drop policy if exists packages_own_delete on storage.objects;
create policy packages_own_update on storage.objects for update to authenticated using (bucket_id = 'packages' and (storage.foldername(name))[1] = auth.uid()::text);
create policy packages_own_delete on storage.objects for delete to authenticated using (bucket_id = 'packages' and (storage.foldername(name))[1] = auth.uid()::text);
