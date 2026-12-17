# Plate reading accuracy test

The project brief asks for plate accuracy on at least 100 team photos, with
daylight and low light reported separately. These tools take the photos from the
model's ESP32-CAM and run them through the gate service's own reader.

## 1. Take the photos (about 60 daylight + 60 low light)

Use the plate cards of the test vehicles (for example TST-1274, TST-1411,
TST-1685, TST-2644). For each card and each light condition take about 10–15
photos, moving the card between shots:

- distance: close, middle, as far as the gate allows
- angle: straight, tilted left/right about 15–20°, slightly from above
- position: centred and near the edges of the picture
- daylight: room lights on or daylight from a window
- low light: room lights off, only a lamp or phone screen nearby

Also take about 5 photos with no card (plate `NONE`): nothing should be read.

Point the camera at the model only, and delete any photo that shows a face.

In PowerShell, from the `python` folder, with the camera on:

```powershell
.venv\Scripts\python tools\capture_accuracy_photos.py TST-1274 daylight --count 15
```

```powershell
.venv\Scripts\python tools\capture_accuracy_photos.py TST-1274 low_light --count 15
```

Repeat for each card. Photos are saved in `accuracy\photos\daylight\` and
`accuracy\photos\low_light\` as `TST-1274_01.jpg`, `TST-1274_02.jpg`, ... Photos
taken another way (phone) work too: put them in those folders, named after the
plate, or list them in a `labels.csv` (columns `file,plate`) in the folder.

## 2. Run the test

```powershell
.venv\Scripts\python tools\plate_accuracy.py --known-from-db
```

It writes `accuracy\REPORT.md` (table per condition), `results.csv` (every photo)
and `results.json`. `--known-from-db` matches reads against the plates registered
in Supabase (read only), as the gate does; without it only the photos' own plates
are used.

## 3. What goes in the report

- the REPORT.md table: photos, exact reads, correct after matching, unreadable,
  mean read time, for daylight and low light
- that unreadable plates go to a security review and are never refused
- a few example photos without faces (optional)

Do not commit `accuracy\photos\`: add it to `.gitignore`.
