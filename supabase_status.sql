-- Lets creators mark a creation as "wip" (work in progress), "beta" or "complete". Run in the Supabase SQL editor. Safe to run again.
alter table public.creations add column if not exists status text not null default 'complete';
alter table public.creations drop constraint if exists creations_status_check;
alter table public.creations add constraint creations_status_check check (status in ('wip', 'beta', 'complete'));
-- owners may change it on their own rows (the row policy creations_update still limits this to author_id = you)
grant update (status) on public.creations to authenticated;
