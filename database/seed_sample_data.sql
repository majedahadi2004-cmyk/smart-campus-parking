-- Sample data for Smart Campus Parking (made-up values only).
-- Run AFTER match_erd.sql and add_inspect_decision.sql. Plates all start with "TST-" so they can never be real.
-- Safe to re-run: it removes the previous sample rows first.
begin;

-- 0. Clear earlier sample rows
delete from public.security_reviews where gate_event_id in (select id from public.gate_events where decision_reason like '%[sample]');
delete from public.gate_events where decision_reason like '%[sample]';
delete from public.visitor_passes where plate_number like 'TST-%';
delete from public.vehicle_permits where vehicle_id in (select id from public.vehicles where plate_number like 'TST-%');
delete from public.vehicles where plate_number like 'TST-%';
delete from public.sensor_events where lot_id in (select id from public.parking_lots where name in ('Lot A','Lot B'));

-- 1. The two lots (added only if missing) and their occupancy (out of 50 each)
insert into public.parking_lots (name, capacity) values ('Lot A', 50), ('Lot B', 50) on conflict (name) do nothing;
update public.parking_lots set occupied_count = 23 where name = 'Lot A';
update public.parking_lots set occupied_count = 41 where name = 'Lot B';

-- 2. Vehicles (12 fake plates; owner left empty because drivers have no accounts)
insert into public.vehicles (plate_number)
select 'TST-' || lpad((1000 + g * 137)::text, 4, '0') from generate_series(1, 12) g;

-- 3. Permits: 8 active, 2 suspended, 1 revoked, 1 expired-but-active
insert into public.vehicle_permits (vehicle_id, permit_type, status, valid_from, valid_until)
select v.id,
       (array['student','faculty','staff','student'])[1 + (v.rn % 4)]::public.permit_type,
       case when v.rn <= 8 then 'active' when v.rn <= 10 then 'suspended' when v.rn = 11 then 'revoked' else 'active' end::permit_status,
       case when v.rn = 12 then current_date - 400 else current_date - 60 end,
       case when v.rn = 12 then current_date - 35  else current_date + 300 end
from (select id, row_number() over (order by plate_number) rn from public.vehicles where plate_number like 'TST-%') v;

-- 4. Visitor passes (host = first active profile)
insert into public.visitor_passes (plate_number, host_id, valid_from, valid_until)
select 'TST-' || (9000 + g), (select user_id from public.profiles where is_active order by role limit 1),
       now() - interval '2 hours' * g, now() + interval '1 day' * (5 - g)
from generate_series(1, 4) g;

-- 5. Sensor events: 60 entry/exit events over the last 8 hours
insert into public.sensor_events (lot_id, event_type, created_at)
select (select id from public.parking_lots where name = case when g % 2 = 0 then 'Lot A' else 'Lot B' end),
       (case when g % 3 = 0 then 'exit' else 'entry' end)::sensor_direction,
       now() - (g * interval '8 minutes')
from generate_series(1, 60) g;

-- 6. Gate events: 200 random events over the last 7 days (needs add_inspect_decision.sql).
--    Times are random but busier in campus daytime (UTC+2), quiet at night.
--    Each event picks a random outcome, roughly:
--      55% allow   - active permit
--       8% allow   - visitor pass
--       9% deny    - unknown plate          3% deny - revoked permit
--      13% inspect - suspended or expired permit, or a random spot check
--      12% review  - plate read unclear (low confidence)
--    Values change on every run. Denied events have no vehicle/permit/pass link (ERD rule).
with plates as materialized (
  select (select array_agg(plate_number order by plate_number) from public.vehicles where plate_number like 'TST-%') v,
         (select array_agg(id order by plate_number) from public.vehicles where plate_number like 'TST-%') vid,
         (select array_agg(plate_number order by plate_number) from public.visitor_passes where plate_number like 'TST-%') vp
), times as materialized (
  select ts from (
    select now() - random() * interval '7 days' ts from generate_series(1, 3000)
  ) c
  where random() < case
          when extract(hour from c.ts + interval '2 hours') between 7 and 9   then 1.0
          when extract(hour from c.ts + interval '2 hours') between 10 and 16 then 0.7
          when extract(hour from c.ts + interval '2 hours') between 17 and 19 then 0.5
          when extract(hour from c.ts + interval '2 hours') between 20 and 22 then 0.15
          else 0.03 end
  limit 200
), rolls as materialized (
  select ts, random() r, random() pick, random() conf_roll, random() lot_roll from times
), events as materialized (
  select ts, lot_roll, conf_roll,
    case when r < 0.55 then 'permit'
         when r < 0.63 then 'visitor'
         when r < 0.72 then 'unknown'
         when r < 0.75 then 'revoked'
         when r < 0.80 then 'suspended'
         when r < 0.84 then 'expired'
         when r < 0.88 then 'spot'
         else 'unclear' end kind,
    pick
  from rolls
), shaped as materialized (
  select e.*,
    -- vehicles 1-8 active, 9-10 suspended, 11 revoked, 12 expired (see step 3)
    case kind
      when 'permit'    then 1 + floor(pick * 8)::int
      when 'spot'      then 1 + floor(pick * 8)::int
      when 'suspended' then 9 + floor(pick * 2)::int
      when 'revoked'   then 11
      when 'expired'   then 12 end vi
  from events e
)
insert into public.gate_events (lot_id, plate_number, confidence, decision, decision_reason, occurred_at, vehicle_id, permit_id, visitor_pass_id)
select (select id from public.parking_lots where name = case when s.lot_roll < 0.5 then 'Lot A' else 'Lot B' end),
       case s.kind
         when 'visitor' then p.vp[1 + floor(s.pick * array_length(p.vp, 1))::int]
         when 'unknown' then 'TST-' || (5000 + floor(s.pick * 1000)::int)
         when 'unclear' then 'TST-' || (7000 + floor(s.pick * 1000)::int)
         else p.v[s.vi] end,
       case when s.kind = 'unclear' then round((0.35 + s.conf_roll * 0.34)::numeric, 2)
            else round((0.85 + s.conf_roll * 0.14)::numeric, 2) end,
       (case s.kind
          when 'permit' then 'allow' when 'visitor' then 'allow'
          when 'unknown' then 'deny' when 'revoked' then 'deny'
          when 'unclear' then 'review'
          else 'inspect' end)::gate_decision,
       case s.kind
         when 'permit'    then 'Plate matches an active permit'
         when 'visitor'   then 'Plate matches a valid visitor pass'
         when 'unknown'   then 'No permit or visitor pass found'
         when 'revoked'   then 'Permit has been revoked'
         when 'suspended' then 'Permit is suspended - security check required'
         when 'expired'   then 'Permit has expired - security check required'
         when 'spot'      then 'Random security spot check'
         else 'Plate read was unclear' end || ' [sample]',
       s.ts,
       case when s.kind in ('permit', 'spot', 'suspended', 'expired') then p.vid[s.vi] end,
       null::uuid,
       null::uuid
from shaped s cross join plates p;

-- link permits and visitor passes to the events that matched them
update public.gate_events g set permit_id = (select p.id from public.vehicle_permits p where p.vehicle_id = g.vehicle_id limit 1)
where g.vehicle_id is not null and g.decision_reason like '%[sample]';
update public.gate_events g set visitor_pass_id = (select id from public.visitor_passes vp where vp.plate_number = g.plate_number limit 1)
where g.decision = 'allow' and g.plate_number like 'TST-9%' and g.decision_reason like '%[sample]';

-- 7. Security reviews: every review and inspect event gets one row.
--    Events from the last 90 minutes, plus about 1 in 8 older ones, are still
--    open; the rest are decided (about 65% allow) a few minutes after the event.
insert into public.security_reviews (gate_event_id, final_decision, reviewer_id, notes, reviewed_at)
select e.id,
       case when e.decided then (case when e.roll < 0.65 then 'allow' else 'deny' end)::review_outcome end,
       case when e.decided then (select user_id from public.profiles where is_active order by role limit 1) end,
       case when e.decided then
         case e.decision when 'inspect' then 'Inspected vehicle at gate (sample)' else 'Checked plate on camera photo (sample)' end end,
       case when e.decided then e.occurred_at + (2 + floor(random() * 9)::int) * interval '1 minute' end
from (select id, decision, occurred_at, random() roll, (occurred_at < now() - interval '90 minutes' and random() > 0.125) decided
      from public.gate_events
      where decision in ('review', 'inspect') and decision_reason like '%[sample]') e;

commit;

select 'vehicles' t, count(*) from public.vehicles union all
select 'vehicle_permits', count(*) from public.vehicle_permits union all
select 'visitor_passes', count(*) from public.visitor_passes union all
select 'sensor_events', count(*) from public.sensor_events union all
select 'gate_events', count(*) from public.gate_events union all
select 'security_reviews', count(*) from public.security_reviews;
