-- Review photos and deleting gate checks.
--
-- 1. gate_events.photo_path: where the photo of a review/inspect check is kept.
--    Only checks that go to a security officer keep a photo; allow and deny
--    photos are still thrown away.
-- 2. A private Storage bucket, gate-photos. The gate service uploads with the
--    service key; admins and security officers can view; only admins can delete.
-- 3. delete_gate_events(ids): admins only. Deletes the checks and their reviews.
--    Photos are deleted first by the app through the Storage API, because
--    Supabase does not allow deleting Storage files from SQL.
--
-- Safe to run more than once.

alter table public.gate_events add column if not exists photo_path text;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('gate-photos', 'gate-photos', false, 2097152, array['image/jpeg'])
on conflict (id) do nothing;

drop policy if exists "gate photos: admin and security can view" on storage.objects;
create policy "gate photos: admin and security can view"
  on storage.objects for select to authenticated
  using (bucket_id = 'gate-photos' and private.has_role(array['admin', 'security']::public.staff_role[]));

drop policy if exists "gate photos: admin can delete" on storage.objects;
create policy "gate photos: admin can delete"
  on storage.objects for delete to authenticated
  using (bucket_id = 'gate-photos' and private.has_role(array['admin']::public.staff_role[]));

create or replace function public.delete_gate_events(event_ids uuid[])
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  deleted integer;
begin
  if not private.has_role(array['admin']::public.staff_role[]) then
    raise exception 'Only admins can delete gate checks.' using errcode = '42501';
  end if;
  delete from public.security_reviews where gate_event_id = any (event_ids);
  delete from public.gate_events where id = any (event_ids);
  get diagnostics deleted = row_count;
  return deleted;
end;
$$;

revoke all on function public.delete_gate_events(uuid[]) from public, anon;
grant execute on function public.delete_gate_events(uuid[]) to authenticated;
