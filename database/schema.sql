-- Smart Campus Parking: complete schema, as it is in Supabase on 8 December 2026.
-- Part 1 of a fresh setup (see database/README.md): types, tables, keys, constraints.
-- Matches the ERD in Task 5 (submissions/task5). Part 2 is security.sql.
-- Run in a new Supabase project: SQL Editor > New query > paste > Run.

begin;

create extension if not exists pgcrypto;  -- gen_random_uuid()

-- enumerated types
create type public.staff_role       as enum ('admin', 'staff', 'security');
create type public.permit_status    as enum ('active', 'suspended', 'revoked');
create type public.gate_decision    as enum ('allow', 'deny', 'review', 'inspect');
create type public.review_outcome   as enum ('allow', 'deny');
create type public.sensor_direction as enum ('entry', 'exit');
create type public.permit_type      as enum ('student', 'faculty', 'staff');

create table public.profiles (
  user_id      uuid primary key references auth.users (id),
  display_name text not null,
  role         public.staff_role not null,
  is_active    boolean not null default true
);

create table public.vehicles (
  id           uuid primary key default gen_random_uuid(),
  plate_number text not null,
  owner_id     uuid references public.profiles (user_id),
  created_at   timestamptz not null default now()
);

create table public.vehicle_permits (
  id          uuid primary key default gen_random_uuid(),
  vehicle_id  uuid not null references public.vehicles (id),
  permit_type public.permit_type not null,
  status      public.permit_status not null default 'active',
  valid_from  date not null,
  valid_until date not null,
  constraint vehicle_permits_dates_check check (valid_until >= valid_from)
);

create table public.visitor_passes (
  id           uuid primary key default gen_random_uuid(),
  plate_number text not null,
  valid_from   timestamptz not null,
  valid_until  timestamptz not null,
  host_id      uuid not null references public.profiles (user_id)
);

create table public.parking_lots (
  id             uuid primary key default gen_random_uuid(),
  name           text not null unique,
  capacity       integer not null,
  occupied_count integer not null default 0,
  is_active      boolean not null default true
);

create table public.sensor_events (
  id         uuid primary key default gen_random_uuid(),
  lot_id     uuid not null references public.parking_lots (id),
  event_type public.sensor_direction not null,
  created_at timestamptz not null default now()
);
create table public.gate_events (
  id              uuid primary key default gen_random_uuid(),
  plate_number    text not null,
  lot_id          uuid references public.parking_lots (id),
  decision        public.gate_decision not null,
  confidence      numeric,
  decision_reason text not null,
  occurred_at     timestamptz not null default now(),
  vehicle_id      uuid references public.vehicles (id) on delete set null,
  permit_id       uuid references public.vehicle_permits (id) on delete set null,
  visitor_pass_id uuid references public.visitor_passes (id) on delete set null,
  photo_path      text
);
create index gate_events_vehicle_id_idx       on public.gate_events (vehicle_id);
create index gate_events_permit_id_idx        on public.gate_events (permit_id);
create index gate_events_visitor_pass_id_idx  on public.gate_events (visitor_pass_id);

create table public.security_reviews (
  id             uuid primary key default gen_random_uuid(),
  gate_event_id  uuid not null references public.gate_events (id),
  reviewer_id    uuid references public.profiles (user_id),
  final_decision public.review_outcome,
  notes          text,
  reviewed_at    timestamptz
);

-- hardening: rules the app already checked, now enforced by the database (applied 30 Nov 2026)
alter table public.vehicles         add constraint vehicles_plate_unique unique (plate_number);
alter table public.security_reviews add constraint one_review_per_event unique (gate_event_id);
alter table public.visitor_passes   add constraint pass_window check (valid_until > valid_from);
alter table public.parking_lots     add constraint lot_counts check (capacity >= 0 and occupied_count between 0 and capacity);
alter table public.gate_events      add constraint confidence_range check (confidence between 0 and 1);
alter table public.security_reviews add constraint notes_length check (char_length(notes) <= 2000);
alter table public.profiles         add constraint name_length check (char_length(display_name) <= 120);

-- Task 5 feedback (8 Dec 2026): lot names are unique (in the table above) and
-- permit_type is an enum (above). See task5_feedback.sql for the change itself.

commit;
