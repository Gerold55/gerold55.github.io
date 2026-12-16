-- BlockSmith store: database rules. Run once in the Supabase SQL editor (safe to run again).
-- The site's JavaScript is public, so the RULES HERE are what protect the data: a hidden button is not a protection.
-- I could not run this against your project: read it, and test with a second account before you rely on it.

-- 1. columns the game's list needs (the site fills them in when a .bsmod is published)
alter table public.creations add column if not exists description text;
alter table public.creations add column if not exists pkg_id      text;
alter table public.creations add column if not exists pkg_version text;
alter table public.creations add column if not exists pkg_license text;
alter table public.creations add column if not exists pkg_kind    text;
alter table public.creations add column if not exists downloads   integer not null default 0;

-- 2. creations: everyone may read; you may add, change and remove only your own
alter table public.creations enable row level security;
drop policy if exists creations_read   on public.creations;
drop policy if exists creations_insert on public.creations;
drop policy if exists creations_update on public.creations;
drop policy if exists creations_delete on public.creations;
create policy creations_read   on public.creations for select using (true);
create policy creations_insert on public.creations for insert to authenticated with check (author_id = auth.uid());
create policy creations_update on public.creations for update to authenticated using (author_id = auth.uid()) with check (author_id = auth.uid());
create policy creations_delete on public.creations for delete to authenticated using (author_id = auth.uid());

-- the claim counter: only this function writes `downloads` (the page calls it with supabase.rpc)
create or replace function public.bump_downloads(creation_id uuid) returns void
language sql security definer set search_path = public as $$
  update public.creations set downloads = downloads + 1 where id = creation_id;
$$;
grant execute on function public.bump_downloads(uuid) to anon, authenticated;

-- owners may edit their listing but never the counter, the author, or the package hash: column privileges, not policy
revoke update on public.creations from authenticated;
grant update (title, description, category, pricing_model, price_cents, pkg_id, pkg_version, pkg_license, pkg_kind) on public.creations to authenticated;

-- 3. nothing is sold, so the page needs no transactions at all: nobody writes them from the browser any more
--    (old rows stay readable to their owners; drop the table later if you do not need the history)
alter table if exists public.transactions enable row level security;
drop policy if exists tx_insert_free on public.transactions;
drop policy if exists tx_read_own on public.transactions;
create policy tx_read_own on public.transactions for select to authenticated using (buyer_id = auth.uid() or creator_id = auth.uid());
revoke insert, update, delete on public.transactions from anon, authenticated;
drop function if exists public.claim_free_creation(uuid);

-- 4. storage: the public "packages" bucket (it must be marked Public in Storage). Anyone may read; you may write only inside a folder named with your own user id
--    (the site uploads to <your id>/<name>.<ext>), and the bucket should refuse files over 50 MB.
drop policy if exists packages_read   on storage.objects;
drop policy if exists packages_insert on storage.objects;
drop policy if exists packages_update on storage.objects;
drop policy if exists packages_delete on storage.objects;
create policy packages_read   on storage.objects for select using (bucket_id = 'packages');
create policy packages_insert on storage.objects for insert to authenticated with check (bucket_id = 'packages' and (storage.foldername(name))[1] = auth.uid()::text);
create policy packages_update on storage.objects for update to authenticated using (bucket_id = 'packages' and (storage.foldername(name))[1] = auth.uid()::text);
create policy packages_delete on storage.objects for delete to authenticated using (bucket_id = 'packages' and (storage.foldername(name))[1] = auth.uid()::text);

-- 5. profiles: public usernames; you edit only your own row
alter table public.profiles enable row level security;
drop policy if exists profiles_read on public.profiles;
drop policy if exists profiles_write on public.profiles;
create policy profiles_read  on public.profiles for select using (true);
create policy profiles_write on public.profiles for all to authenticated using (id = auth.uid()) with check (id = auth.uid());

-- Everything is free and public, like Luanti's ContentDB: anyone may download without an account, you sign in only to publish.
-- Stripe columns (profiles.stripe_connect_id, creations.price_cents / pricing_model) can stay unused or be dropped later.
