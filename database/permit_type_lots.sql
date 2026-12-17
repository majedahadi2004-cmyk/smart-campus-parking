-- Migration 11 (17 Dec 2026): permit rules by lot and time of day.
-- Which permit type may park in which lot, and between which hours (campus time,
-- Asia/Beirut). Matches PermitTypeLot in the project brief's ERD, with the
-- allowed hours kept per lot. No existing table or row changes. While this table
-- is empty the gate decides exactly as before.
-- Run in the Supabase dashboard: SQL Editor -> New query -> paste -> Run.

begin;

create table public.permit_type_lots (
  permit_type  public.permit_type not null,
  lot_id       uuid not null references public.parking_lots(id) on delete cascade,
  allowed_from time not null default '00:00',
  allowed_to   time not null default '24:00',
  primary key (permit_type, lot_id),
  constraint permit_type_lots_hours check (allowed_from < allowed_to)
);

alter table public.permit_type_lots enable row level security;

create policy permit_type_lots_read_staff on public.permit_type_lots as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])));
create policy permit_type_lots_admin_insert on public.permit_type_lots as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role])));
create policy permit_type_lots_admin_update on public.permit_type_lots as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role])));
create policy permit_type_lots_admin_delete on public.permit_type_lots as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));

-- Starting rules (approved 17 Dec 2026): faculty both lots all day,
-- staff both lots 06:00-20:00, students Lot B only 07:00-22:00.
insert into public.permit_type_lots (permit_type, lot_id, allowed_from, allowed_to)
select r.permit_type::public.permit_type, l.id, r.allowed_from::time, r.allowed_to::time
from (values
  ('faculty', 'Lot A', '00:00', '24:00'),
  ('faculty', 'Lot B', '00:00', '24:00'),
  ('staff',   'Lot A', '06:00', '20:00'),
  ('staff',   'Lot B', '06:00', '20:00'),
  ('student', 'Lot B', '07:00', '22:00')
) as r(permit_type, lot_name, allowed_from, allowed_to)
join public.parking_lots l on l.name = r.lot_name;

commit;

-- Check: expect 5 rows.
select t.permit_type, l.name, t.allowed_from, t.allowed_to
from public.permit_type_lots t join public.parking_lots l on l.id = t.lot_id
order by t.permit_type, l.name;
