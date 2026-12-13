-- Physical model (hardware/model): Lot A and Lot B have 4 spaces each.
-- Applied 13 December 2026 (approved by the project owner). Replaces the 50-space demo setting
-- (demo_lot_capacity.sql and the capacity line in match_erd.sql; do not run those again).
-- Both lots start empty; the bay sensors set occupied_count once the model is running.
-- One statement per lot, so the lot_counts check (occupied_count <= capacity) holds.

update public.parking_lots set capacity = 4, occupied_count = 0
where name in ('Lot A', 'Lot B');

select name, capacity, occupied_count, is_active from public.parking_lots order by name;
