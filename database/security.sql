-- Smart Campus Parking: row-level security, the role check and the database
-- functions, copied from the live Supabase project on 8 December 2026
-- (pg_policies and pg_get_functiondef). Part 2 of a fresh setup; run after schema.sql,
-- then tighten_vehicle_policies.sql (applied later the same day: vehicles and
-- permits became admin-only, replacing the four *_staff insert/update policies below).
--
-- How access works:
--   * Every table has row-level security on. Nothing is readable or writable
--     unless a policy below allows it.
--   * private.has_role(...) is true when the signed-in user has an active
--     profile with one of the given roles.
--   * The /api routes in python/app/api.py send the user's own token, so these
--     policies apply to them too (a second check after the server's role check).
--   * The gate service records checks with the secret key (record_gate_check),
--     which only ever lives on the server.

begin;

-- ---------------------------------------------------------------- role check

create schema if not exists private;

create or replace function private.has_role(required_roles public.staff_role[])
returns boolean
language sql
stable security definer
set search_path to ''
as $function$
  select exists (
    select 1 from public.profiles p
    where p.user_id = (select auth.uid())
      and p.is_active
      and p.role = any (required_roles)
  );
$function$;

-- ---------------------------------------------------------------- row-level security on

alter table public.gate_events      enable row level security;
alter table public.parking_lots     enable row level security;
alter table public.profiles         enable row level security;
alter table public.security_reviews enable row level security;
alter table public.sensor_events    enable row level security;
alter table public.vehicle_permits  enable row level security;
alter table public.vehicles         enable row level security;
alter table public.visitor_passes   enable row level security;

-- ---------------------------------------------------------------- policies

create policy gate_events_read_admin_security on public.gate_events as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])));

create policy parking_lots_admin_delete on public.parking_lots as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));
create policy parking_lots_admin_insert on public.parking_lots as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role])));
create policy parking_lots_read_staff on public.parking_lots as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])));

create policy profiles_admin_delete on public.profiles as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));
create policy profiles_admin_insert on public.profiles as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role])));
create policy profiles_admin_update on public.profiles as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role])));
create policy profiles_read_self_or_admin on public.profiles as permissive for select to authenticated
  using (((user_id = (select auth.uid())) or (select private.has_role(array['admin'::staff_role]))));

create policy security_reviews_read_admin_security on public.security_reviews as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])));
create policy security_reviews_update_admin_security on public.security_reviews as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])))
  with check (((select private.has_role(array['admin'::staff_role, 'security'::staff_role]))
               and ((reviewer_id is null) or (reviewer_id = (select auth.uid())))));

create policy sensor_events_read_admin_security on public.sensor_events as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])));

create policy permits_delete_admin on public.vehicle_permits as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));
create policy permits_insert_staff on public.vehicle_permits as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role])));
create policy permits_read_staff on public.vehicle_permits as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])));
create policy permits_update_staff on public.vehicle_permits as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role])));

create policy vehicles_delete_admin on public.vehicles as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));
create policy vehicles_insert_staff on public.vehicles as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role])));
create policy vehicles_read_staff on public.vehicles as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])));
create policy vehicles_update_staff on public.vehicles as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role])));

create policy visitor_passes_delete_admin on public.visitor_passes as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));
create policy visitor_passes_insert_staff on public.visitor_passes as permissive for insert to authenticated
  with check (((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role]))
               and (host_id = (select auth.uid()))));
create policy visitor_passes_read_staff on public.visitor_passes as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])));
create policy visitor_passes_update_staff on public.visitor_passes as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role, 'staff'::staff_role, 'security'::staff_role])));

-- ---------------------------------------------------------------- functions
-- The full definitions are in their own files (kept in step with the live project):
--   record_gate_check.sql         record_gate_check(...)   gate service, secret key only
--   review_plate_correction.sql   decide_review(...)       admin/security, used by POST /api/reviews/{id}/decision
--   review_photos_and_delete.sql  delete_gate_events(...)  admin; also the gate-photos bucket and its two policies
--   driver_lot_availability.sql   lot_availability()       public driver page (names and counts only)

commit;
