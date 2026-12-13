-- Demo dataset: Lot A and Lot B have 50 spaces each.
-- Run this in the Supabase SQL Editor.
-- The guard stops a lot from being set below its current occupied count.
update public.parking_lots
set capacity = 50
where name in ('Lot A', 'Lot B')
  and is_active = true
  and occupied_count <= 50;

select name, capacity, occupied_count, is_active
from public.parking_lots
where name in ('Lot A', 'Lot B')
order by name;
