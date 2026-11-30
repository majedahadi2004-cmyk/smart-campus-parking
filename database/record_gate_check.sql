-- Saves one gate check from the Python gate service (PYTHON_PROMPT.md phase 1).
-- The gate event and, for "review" or "inspect", its open security review are
-- saved together in one step, so a case can never be missing from the Reviews tab.
-- Only the service role (the Python server) may call it. Safe to re-run.

create or replace function public.record_gate_check(
  p_plate_number text,
  p_lot_id uuid,
  p_decision public.gate_decision,
  p_confidence numeric,
  p_decision_reason text,
  p_vehicle_id uuid default null,
  p_permit_id uuid default null,
  p_visitor_pass_id uuid default null
)
returns uuid
language plpgsql
set search_path = ''
as $$
declare
  v_event_id uuid;
begin
  insert into public.gate_events
    (plate_number, lot_id, decision, confidence, decision_reason, vehicle_id, permit_id, visitor_pass_id)
  values
    (upper(btrim(p_plate_number)), p_lot_id, p_decision, p_confidence, btrim(p_decision_reason),
     p_vehicle_id, p_permit_id, p_visitor_pass_id)
  returning id into v_event_id;

  if p_decision in ('review', 'inspect') then
    insert into public.security_reviews (gate_event_id) values (v_event_id);
  end if;

  return v_event_id;
end;
$$;

revoke all on function public.record_gate_check(text, uuid, public.gate_decision, numeric, text, uuid, uuid, uuid) from public, anon, authenticated;
grant execute on function public.record_gate_check(text, uuid, public.gate_decision, numeric, text, uuid, uuid, uuid) to service_role;
