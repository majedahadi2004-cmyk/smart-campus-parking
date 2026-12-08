-- Task 5 feedback (8 Dec 2026): two schema fixes.
--  1. parking_lots.name must be unique (two lots cannot share a name).
--  2. permit_type becomes an enum, like the other fixed lists, replacing the
--     permit_type_check CHECK constraint added on 30 Nov 2026.
-- Applied 8 Dec 2026 in the Supabase SQL Editor. Changes no data. Runs as one transaction: if any step fails, nothing changes.

begin;

alter table public.parking_lots add constraint parking_lots_name_unique unique (name);

create type public.permit_type as enum ('student', 'faculty', 'staff');
alter table public.vehicle_permits drop constraint permit_type_check;
-- older 1-80 character length check on the text column; the enum replaces it
alter table public.vehicle_permits drop constraint vehicle_permits_permit_type_check;
alter table public.vehicle_permits
  alter column permit_type type public.permit_type using permit_type::public.permit_type;

commit;

-- Check: expect parking_lots_name_unique, and permit_type with udt_name permit_type.
select conname from pg_constraint where conname = 'parking_lots_name_unique'
union all
select column_name || ' : ' || udt_name from information_schema.columns
where table_schema = 'public' and table_name = 'vehicle_permits' and column_name = 'permit_type';
