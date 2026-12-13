-- OPTIONAL, for demos on the physical model (hardware/model) only: Lot A and Lot B with 4 spaces each.
-- Not the normal setting: the course tasks use 50 spaces per lot. It was applied on 13 Dec 2026 and
-- undone the same day (back to 50, with 23 and 41 taken). To go back after a model demo, run
-- demo_lot_capacity.sql and the occupancy lines of seed_sample_data.sql.
-- Both lots start empty; the bay sensors set occupied_count once the model is running.
-- One statement per lot, so the lot_counts check (occupied_count <= capacity) holds.

update public.parking_lots set capacity = 4, occupied_count = 0
where name in ('Lot A', 'Lot B');

select name, capacity, occupied_count, is_active from public.parking_lots order by name;
