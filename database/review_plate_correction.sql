-- Lets a security officer or admin decide a review and, if needed, correct the
-- plate the camera read (UC-06 step 4). Browser users cannot update gate_events
-- directly, so this function does both updates in one step after checking the
-- caller's role.
--
-- Returns true when the review was decided, false when another officer had
-- already decided it. Raises an error when the review does not exist.
-- Safe to re-run.

create or replace function public.decide_review(
  review_id uuid,
  decision public.review_outcome,
  note text default null,
  corrected_plate text default null
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_gate_event_id uuid;
  v_plate text := upper(btrim(coalesce(corrected_plate, '')));
begin
  if not private.has_role(array['admin', 'security']::public.staff_role[]) then
    raise exception 'Only active admin or security staff can decide reviews.' using errcode = '42501';
  end if;

  select r.gate_event_id into v_gate_event_id
  from public.security_reviews r
  where r.id = review_id;
  if not found then
    raise exception 'Review % was not found.', review_id using errcode = 'P0002';
  end if;

  if length(v_plate) > 32 then
    raise exception 'The plate can be at most 32 characters.' using errcode = '22001';
  end if;

  -- Only an open review is decided, so two officers cannot both decide it.
  update public.security_reviews r
  set final_decision = decision,
      notes = nullif(btrim(note), ''),
      reviewer_id = (select auth.uid()),
      reviewed_at = now()
  where r.id = review_id
    and r.final_decision is null;
  if not found then
    return false;
  end if;

  if v_plate <> '' then
    update public.gate_events g
    set plate_number = v_plate
    where g.id = v_gate_event_id;
  end if;

  return true;
end;
$$;

revoke all on function public.decide_review(uuid, public.review_outcome, text, text) from public, anon;
grant execute on function public.decide_review(uuid, public.review_outcome, text, text) to authenticated;
