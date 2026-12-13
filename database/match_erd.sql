-- Make the Supabase schema match the project ERD (Smart_Campus_Parking_Deliverables.docx).
-- Applied 4 November 2026. Runs as one transaction: either everything changes or nothing does.
begin;

-- parking_lots: 50 spaces per lot; ERD columns only (later changed to 4 by model_lot_capacity.sql)
update public.parking_lots set capacity = 50
where name in ('Lot A', 'Lot B') and occupied_count <= 50;
alter table public.parking_lots drop column created_at, drop column updated_at;

-- profiles: ERD columns only (user_id, display_name, role, is_active)
alter table public.profiles drop column created_at, drop column updated_at;

-- vehicles: id, plate_number, owner_id (FK profiles), created_at
alter table public.vehicles rename column created_by to owner_id;
alter table public.vehicles rename constraint vehicles_created_by_fkey to vehicles_owner_id_fkey;
alter table public.vehicles drop column owner_name;

-- vehicle_permits: id, vehicle_id, permit_type, valid_from (date), valid_until (date), status
alter table public.vehicle_permits drop column created_by, drop column created_at;
alter table public.vehicle_permits drop constraint vehicle_permits_check;
alter table public.vehicle_permits
  alter column valid_from type date using valid_from::date,
  alter column valid_until type date using valid_until::date;
alter table public.vehicle_permits add constraint vehicle_permits_dates_check check (valid_until >= valid_from);

-- visitor_passes: id, plate_number, host_id (FK profiles), valid_from, valid_until
alter table public.visitor_passes rename column created_by to host_id;
alter table public.visitor_passes rename constraint visitor_passes_created_by_fkey to visitor_passes_host_id_fkey;
alter table public.visitor_passes drop column host_name, drop column created_at;

-- sensor_events: id, lot_id, event_type (entry | exit), created_at
alter table public.sensor_events rename column direction to event_type;
alter table public.sensor_events rename column occurred_at to created_at;
alter table public.sensor_events alter column created_at set default now();
alter table public.sensor_events drop column event_id, drop column accepted, drop column received_at;

-- gate_events: add links to the matched vehicle, permit or visitor pass
alter table public.gate_events
  add column vehicle_id uuid references public.vehicles(id) on delete set null,
  add column permit_id uuid references public.vehicle_permits(id) on delete set null,
  add column visitor_pass_id uuid references public.visitor_passes(id) on delete set null;
create index gate_events_vehicle_id_idx on public.gate_events (vehicle_id);
create index gate_events_permit_id_idx on public.gate_events (permit_id);
create index gate_events_visitor_pass_id_idx on public.gate_events (visitor_pass_id);

-- security_reviews: id, gate_event_id, reviewer_id, final_decision, notes, reviewed_at
drop policy security_reviews_update_admin_security on public.security_reviews;
alter table public.security_reviews rename column reviewed_by to reviewer_id;
alter table public.security_reviews rename constraint security_reviews_reviewed_by_fkey to security_reviews_reviewer_id_fkey;
alter table public.security_reviews rename column outcome to final_decision;
alter table public.security_reviews drop column assigned_to, drop column created_at;
create policy security_reviews_update_admin_security on public.security_reviews
  for update to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])))
  with check (
    (select private.has_role(array['admin'::staff_role, 'security'::staff_role]))
    and (reviewer_id is null or reviewer_id = (select auth.uid()))
  );

commit;
