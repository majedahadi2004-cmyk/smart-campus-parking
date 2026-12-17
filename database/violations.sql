-- Migration 12 (18 Dec 2026): violation reports (project brief: "let security
-- record a violation with a photo"; Violation in the brief's ERD).
-- New enum and table only; no existing table or row changes. Photos go in the
-- existing private gate-photos bucket under violations/ (same view/delete
-- policies) and are deleted by the gate service after PHOTO_RETENTION_DAYS.
-- Run in the Supabase dashboard: SQL Editor -> New query -> paste -> Run.

begin;

create type public.violation_type as enum ('no_permit', 'wrong_lot', 'outside_hours', 'blocking', 'other');

create table public.violations (
  id             uuid primary key default gen_random_uuid(),
  plate_number   text not null,
  vehicle_id     uuid references public.vehicles(id) on delete set null,
  lot_id         uuid references public.parking_lots(id) on delete set null,
  violation_type public.violation_type not null,
  note           text,
  photo_path     text,
  reported_by    uuid not null references public.profiles(user_id),
  occurred_at    timestamptz not null default now(),
  constraint violation_plate check (char_length(plate_number) between 2 and 32),
  constraint violation_note check (note is null or char_length(note) <= 500)
);

create index violations_occurred_at on public.violations (occurred_at desc);

alter table public.violations enable row level security;

create policy violations_read_admin_security on public.violations as permissive for select to authenticated
  using ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])));
-- An officer reports in their own name only.
create policy violations_insert_admin_security on public.violations as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role, 'security'::staff_role])) and reported_by = (select auth.uid()));
create policy violations_admin_delete on public.violations as permissive for delete to authenticated
  using ((select private.has_role(array['admin'::staff_role])));

commit;

-- Check: expect the table with 0 rows.
select count(*) as violations from public.violations;
