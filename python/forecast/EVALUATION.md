# Occupancy forecast: evaluation

Output of `app.forecast.evaluate()` on 18 December 2026 (run it again with
`.venv/Scripts/python -c "from app.forecast import evaluate; print(evaluate())"`).

| | Mean absolute error (spaces, 50-space lot) |
|---|---|
| Model, both lots | **1.72** |
| Baseline "same hour last week", both lots | 2.05 |
| Model, Lot A / baseline | 1.90 / 2.05 |
| Model, Lot B / baseline | 1.53 / 2.05 |

Trained on 2,688 lot-hours (28 Sep – 22 Nov 2026), tested on the 672 held-out
lot-hours of the last 14 days (23 Nov – 6 Dec 2026). The model's error is about
16 % lower than the baseline's.

## Data: synthetic

The project does not have enough real sensor history to train a forecast (the main
risk named in the project brief). As the brief allows, the history is **generated**:

- `forecast/timetable.csv`: a made-up weekly class timetable (Mon–Sat blocks and
  the students expected for each).
- `tools/make_history.py`: ten weeks of hourly counts for Lot A and Lot B
  (50 spaces each) from the timetable, a staff base during working hours (larger
  in Lot A), weekday effects (Friday and Saturday quieter), a busier or quieter
  week now and then, and random noise. Fixed seed, so the file is the same every run.

The numbers above therefore show that the method works and beats the baseline on
data with this shape; they do not show accuracy on the real campus.

## Method

Ridge regression written with numpy (scikit-learn is not installed in the gate
service's environment). Inputs: lot, day of week, hour of day, students scheduled
in that hour and the next, and their interactions with the lot. It predicts the
share of the lot taken, so the same model serves the 50-space lots and the 4-bay
lots of the physical model. Predictions are clipped to 0..capacity.

`predict(lot, from_datetime, hours, capacity, observed)` can take the lot's count
right now (`observed`) and pulls the first hours toward it; the pull halves every hour.

## Limits

- Synthetic history and timetable (above).
- No holidays, exam weeks or events beyond the random weekly factor.
- The model is retrained from the CSV when the service starts; it does not yet
  learn from the real `sensor_events`. That hook is the next step once real counts
  have built up.
