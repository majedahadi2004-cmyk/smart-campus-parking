-- Task 7, applied 8 Dec 2026 in the Supabase SQL Editor: only admins may add or change
-- vehicles and permits, as the app (Permits tab) and the API (/api/vehicles,
-- /api/permits) already require. Today the database also lets the "staff" role
-- do it, so this closes the gap between the two checks.
-- Changes no data. Runs as one transaction.

begin;

drop policy permits_insert_staff on public.vehicle_permits;
drop policy permits_update_staff on public.vehicle_permits;
drop policy vehicles_insert_staff on public.vehicles;
drop policy vehicles_update_staff on public.vehicles;

create policy permits_insert_admin on public.vehicle_permits as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role])));
create policy permits_update_admin on public.vehicle_permits as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role])));
create policy vehicles_insert_admin on public.vehicles as permissive for insert to authenticated
  with check ((select private.has_role(array['admin'::staff_role])));
create policy vehicles_update_admin on public.vehicles as permissive for update to authenticated
  using ((select private.has_role(array['admin'::staff_role])))
  with check ((select private.has_role(array['admin'::staff_role])));

commit;
