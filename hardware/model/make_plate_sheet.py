"""Draws plate_test_sheet.html: test plate cards in 5 letter heights, to find
which size the ESP32-CAM reads reliably at the model's camera distance.

    python make_plate_sheet.py      then print the HTML to PDF with Edge (see README)

Letter height means the height of a capital letter (cap height). Arial Narrow's cap
height is 0.716 of the font size, so font-size = height / 0.716.
"""
from pathlib import Path

HERE = Path(__file__).parent
SIZES = [4, 5, 6, 8, 10]                     # letter height in mm
PER_ROW = {8: 3, 10: 2}                      # big cards: only as many as fit on one line
PLATES = [("TST-1274", "active permit → allow"), ("TST-2507", "permit cancelled → deny"),
          ("TST-2644", "permit expired → inspect"), ("TST-5000", "visitor pass ended, not registered → deny")]
CAP = 0.716


def card(plate, mm):
    font = mm / CAP
    pad_v, pad_h = mm * 0.32, mm * 0.45
    return (f'<div class="cut"><div class="plate" style="font-size:{font:.2f}mm;padding:{pad_v:.2f}mm {pad_h:.2f}mm;'
            f'border-width:{max(0.3, mm * 0.06):.2f}mm">{plate}</div></div>')


rows = []
for mm in SIZES:
    note = " · start here" if mm == 6 else ""
    cards = "".join(card(p, mm) for p, _ in PLATES[:PER_ROW.get(mm, 4)])
    rows.append(f'<section class="row"><h3>{mm} mm letters{note} <span class="dim" data-mm="{mm}"></span></h3><div class="cards">{cards}</div></section>')

legend = "".join(f"<li><b>{p}</b>: {what}</li>" for p, what in PLATES)
grid_rows = "".join(f"<tr><td><b>{mm} mm</b></td>" + "<td></td>" * 4 + "</tr>" for mm in SIZES)

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Plate test sheet</title>
<style>
@page {{ size: A4; margin: 12mm; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 9pt; color: #111; margin: 0; }}
h1 {{ font-size: 15pt; color: #176b4b; margin: 0 0 1mm; }}
h3 {{ font-size: 9.5pt; margin: 0 0 1.5mm; color: #176b4b; }}
.sub {{ color: #555; margin: 0 0 3mm; }}
.row {{ margin-bottom: 4mm; break-inside: avoid; }}
.cards {{ display: flex; flex-wrap: wrap; gap: 0; align-items: flex-start; }}
.cut {{ border: 0.2mm dashed #999; padding: 2mm; }}
.plate {{ font-family: "Arial Narrow", Arial, sans-serif; font-weight: 700; line-height: 1; letter-spacing: 0.04em;
          background: #fff; color: #000; border: solid #000; border-radius: 0.6mm; white-space: nowrap; }}
.bar {{ display: flex; margin: 1mm 0 0.5mm; }} .bar span {{ width: 10mm; height: 2mm; border: 0.2mm solid #000; box-sizing: border-box; }}
.bar span:nth-child(odd) {{ background: #000; }}
.box {{ background: #f4f4f4; border-left: 1mm solid #176b4b; padding: 2mm 3mm; margin: 3mm 0; }}
ol, ul {{ margin: 1mm 0 1mm 5mm; padding: 0; }} li {{ margin-bottom: 0.6mm; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1.5mm; }}
th, td {{ border: 0.25mm solid #999; padding: 1.6mm; text-align: left; font-size: 8.5pt; }} th {{ background: #eef5f1; }}
h3 .dim {{ color: #555; font-weight: 400; }}
.small {{ font-size: 8pt; color: #555; }}
.cols {{ display: flex; gap: 6mm; }} .cols > div {{ flex: 1; }}
</style></head><body>
<h1>Plate test sheet for the ESP32-CAM</h1>
<p class="sub">Smart Campus Parking · model board · print on matte white paper at <b>100% / Actual size</b> (not "Fit to page"), then check the scale bar.</p>
<div class="bar"><span></span><span></span><span></span><span></span><span></span></div>
<p class="small">Scale bar: 50 mm (five 10 mm blocks). If it isn't 50 mm, the letter sizes below are wrong: reprint at 100%.</p>
{''.join(rows)}
<div class="cols"><div>
<div class="box"><b>How to test</b>
<ol>
  <li>Cut out one card of each size along the dashed lines.</li>
  <li>Hold or tape the card where a car's front would be at the stop line; the camera at your planned distance (start with 10 cm), facing the card straight on, with even light.</li>
  <li>Gate tab → <b>Capture and check</b> (or open the camera's <code>/capture</code> in a browser to look at the photo first).</li>
  <li>Write down whether the plate was read right and the confidence shown. Do each size 3 times.</li>
  <li>Use the <b>smallest size that reads right all 3 times at 70% or more</b>, one size bigger to be safe.</li>
</ol></div>
<p class="small">The plates are test plates in the database, so the decision also shows the rules working:</p>
<ul class="small">{legend}</ul>
</div><div>
<b>Results (confidence %, or ✗ if read wrong)</b>
<table><tr><th>Letters</th><th>Try 1</th><th>Try 2</th><th>Try 3</th><th>Distance</th></tr>{grid_rows}</table>
<p class="small">Blurry photos at 8–10 cm usually mean the lens is focused too far: turn it gently to refocus, or move the camera back and use a bigger size. Avoid glossy tape over the card (glare).</p>
</div></div>
<script>
document.querySelectorAll('.dim').forEach(function (el) {{
  var plate = el.closest('.row').querySelector('.plate'), r = plate.getBoundingClientRect(), px = 96 / 25.4;
  el.textContent = '· card ' + Math.round(r.width / px) + ' x ' + Math.round(r.height / px) + ' mm';
}});
</script>
</body></html>"""
(HERE / "plate_test_sheet.html").write_text(page, encoding="utf-8")
print("plate_test_sheet.html")
