-- Fixes "permission denied for table user_skins" (and the same for the other tables the page uses).
-- That message means the signed-in role has no PRIVILEGE on the table (a missing GRANT); it is not a row-level-security message.
-- Run in the Supabase SQL editor. Safe to run again.

-- table privileges: signed-in users may read and change rows; row-level security below limits them to their own
grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on public.user_skins to authenticated;
grant select on public.profiles   to anon, authenticated;
grant insert, update on public.profiles to authenticated;
grant select on public.creations  to anon, authenticated;
grant insert, delete on public.creations to authenticated;          -- update is column-limited in supabase_store.sql
grant select on public.transactions to authenticated;

-- skins: you see, add and remove only your own
alter table public.user_skins enable row level security;
drop policy if exists user_skins_select on public.user_skins;
drop policy if exists user_skins_insert on public.user_skins;
drop policy if exists user_skins_update on public.user_skins;
drop policy if exists user_skins_delete on public.user_skins;
create policy user_skins_select on public.user_skins for select to authenticated using (user_id = auth.uid());
create policy user_skins_insert on public.user_skins for insert to authenticated with check (user_id = auth.uid());
create policy user_skins_update on public.user_skins for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy user_skins_delete on public.user_skins for delete to authenticated using (user_id = auth.uid());

-- the public "skins" storage bucket: read by anyone, write only inside a folder named with your own user id
drop policy if exists skins_read   on storage.objects;
drop policy if exists skins_insert on storage.objects;
drop policy if exists skins_update on storage.objects;
drop policy if exists skins_delete on storage.objects;
create policy skins_read   on storage.objects for select using (bucket_id = 'skins');
create policy skins_insert on storage.objects for insert to authenticated with check (bucket_id = 'skins' and (storage.foldername(name))[1] = auth.uid()::text);
create policy skins_update on storage.objects for update to authenticated using (bucket_id = 'skins' and (storage.foldername(name))[1] = auth.uid()::text);
create policy skins_delete on storage.objects for delete to authenticated using (bucket_id = 'skins' and (storage.foldername(name))[1] = auth.uid()::text);
