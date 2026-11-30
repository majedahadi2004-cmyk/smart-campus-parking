-- Lets the driver view (Screen 3, UC-02) show lot availability to people who
-- are not signed in. Instead of opening the parking_lots table to anonymous
-- users, this function returns only the lot name and counts for open lots.
-- Safe to re-run.

create or replace function public.lot_availability()
returns table (name text, capacity integer, occupied_count integer)
language sql
stable
security definer
set search_path = ''
as $$
  select l.name, l.capacity, l.occupied_count
  from public.parking_lots l
  where l.is_active
  order by l.name;
$$;

revoke all on function public.lot_availability() from public;
grant execute on function public.lot_availability() to anon, authenticated;
