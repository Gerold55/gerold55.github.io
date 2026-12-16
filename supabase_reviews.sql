-- Reviews: one star rating (1-5) and a short comment per person per creation. Run in the Supabase SQL editor. Safe to run again.
-- Needs the tables from supabase_store.sql (creations, profiles).

create table if not exists public.reviews (
  id          uuid primary key default gen_random_uuid(),
  creation_id uuid not null references public.creations(id) on delete cascade,
  user_id     uuid not null references public.profiles(id) on delete cascade,
  rating      int  not null check (rating between 1 and 5),
  body        text not null default '' check (char_length(body) <= 1000),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (creation_id, user_id)
);
create index if not exists reviews_creation_idx on public.reviews (creation_id, created_at desc);

alter table public.reviews enable row level security;
drop policy if exists reviews_read   on public.reviews;
drop policy if exists reviews_insert on public.reviews;
drop policy if exists reviews_update on public.reviews;
drop policy if exists reviews_delete on public.reviews;
create policy reviews_read   on public.reviews for select using (true);
-- you can review someone else's creation, once, as yourself (not your own work)
create policy reviews_insert on public.reviews for insert to authenticated
  with check (user_id = auth.uid() and not exists (select 1 from public.creations c where c.id = creation_id and c.author_id = auth.uid()));
create policy reviews_update on public.reviews for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy reviews_delete on public.reviews for delete to authenticated using (user_id = auth.uid());

revoke all on public.reviews from anon, authenticated;
grant select on public.reviews to anon, authenticated;
grant insert (creation_id, user_id, rating, body) on public.reviews to authenticated;
grant update (rating, body, updated_at) on public.reviews to authenticated;
grant delete on public.reviews to authenticated;

create or replace function public.touch_review() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists reviews_touch on public.reviews;
create trigger reviews_touch before update on public.reviews for each row execute function public.touch_review();

-- the average and the count per creation (for the stars on the cards)
create or replace view public.creation_ratings as
  select creation_id, round(avg(rating)::numeric, 2) as avg_rating, count(*)::int as reviews from public.reviews group by creation_id;
grant select on public.creation_ratings to anon, authenticated;
