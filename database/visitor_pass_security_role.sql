-- UC-08 says security officers issue visitor passes. Until now only admin and
-- staff could create or change them, and only the host could change a pass.
-- After this script:
--   * admin, staff and security can create a pass, always as its host;
--   * admin, staff and security can change (for example extend) any pass.
-- Reading and deleting are unchanged. Safe to re-run.

drop policy if exists visitor_passes_insert_staff on public.visitor_passes;
create policy visitor_passes_insert_staff
  on public.visitor_passes
  for insert
  to authenticated
  with check (
    (select private.has_role(array['admin', 'staff', 'security']::public.staff_role[]))
    and host_id = (select auth.uid())
  );

drop policy if exists visitor_passes_update_staff on public.visitor_passes;
create policy visitor_passes_update_staff
  on public.visitor_passes
  for update
  to authenticated
  using ((select private.has_role(array['admin', 'staff', 'security']::public.staff_role[])))
  with check ((select private.has_role(array['admin', 'staff', 'security']::public.staff_role[])));
