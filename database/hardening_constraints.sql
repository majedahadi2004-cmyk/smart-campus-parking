-- Hardening constraints (Task 5, Section 08): rules the app already checks,
-- now enforced by the database too.
-- Run in the Supabase dashboard: SQL Editor > New query > paste > Run.
-- It runs as one transaction: if any existing row breaks a rule, nothing is
-- changed and the error names the constraint that failed.

begin;

alter table public.vehicles         add constraint vehicles_plate_unique unique (plate_number);
alter table public.security_reviews add constraint one_review_per_event unique (gate_event_id);
alter table public.visitor_passes   add constraint pass_window check (valid_until > valid_from);
alter table public.parking_lots     add constraint lot_counts check (capacity >= 0 and occupied_count between 0 and capacity);
alter table public.gate_events      add constraint confidence_range check (confidence between 0 and 1);
alter table public.vehicle_permits  add constraint permit_type_check check (permit_type in ('student', 'faculty', 'staff'));
alter table public.security_reviews add constraint notes_length check (char_length(notes) <= 2000);
alter table public.profiles         add constraint name_length check (char_length(display_name) <= 120);

commit;

-- Check: should list all 8 names.
select conrelid::regclass as table_name, conname
from pg_constraint
where conname in ('vehicles_plate_unique', 'one_review_per_event', 'pass_window', 'lot_counts',
                  'confidence_range', 'permit_type_check', 'notes_length', 'name_length')
order by 1, 2;
