"""Laser-cut files for the model board, double-wall corrugated cardboard (about 6.5 mm).

Run with any Python 3: python make_laser_files.py
Writes, next to this script:
  top_plate.svg / .dxf     400 x 330 mm  the parking surface (holes + engraved layout)
  bottom_plate.svg / .dxf  400 x 330 mm  holds the breadboards and power parts
  parts_sheet.svg / .dxf   walls, support posts, camera post, LCD stand, barrier arm
  laser_cut_drawing.html   drawing for the shop (print to PDF with Edge, see README)

Colours / DXF layers: red CUT (cut through), blue SCORE (light line, do not cut
through), black ENGRAVE (text, light). Layout and positions match make_template.py.
"""
from pathlib import Path

HERE = Path(__file__).parent
T = 6.5                                   # double-wall cardboard thickness (slot width); shop: set to the real thickness
W, H = 400, 330                           # plates
WALL_H = 35                               # gap between the plates
PIX_R, WIRE_R, LCD_R = 6.0, 3.0, 4.0      # 12 mm bullet pixels push-fit, 6 mm wire holes, 8 mm LCD bundle

# ---------------------------------------------------------------- drawing model
class Sheet:
    def __init__(self, name, w, h):
        self.name, self.w, self.h, self.items = name, w, h, []
    def line(self, layer, x1, y1, x2, y2): self.items.append(("line", layer, x1, y1, x2, y2))
    def circle(self, layer, x, y, r): self.items.append(("circle", layer, x, y, r))
    def poly(self, layer, pts, closed=True): self.items.append(("poly", layer, pts, closed))
    def rect(self, layer, x, y, w, h): self.poly(layer, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    def text(self, x, y, s, size=4, anchor="middle"): self.items.append(("text", "ENGRAVE", x, y, s, size, anchor))

COL = {"CUT": "#FF0000", "SCORE": "#0000FF", "ENGRAVE": "#000000"}
ACI = {"CUT": 1, "SCORE": 5, "ENGRAVE": 7}

def svg(sh, legend=True):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{sh.w}mm" height="{sh.h}mm" viewBox="0 0 {sh.w} {sh.h}" '
         'font-family="Arial, sans-serif">']
    for it in sh.items:
        k, layer = it[0], it[1]
        st = f'fill="none" stroke="{COL[layer]}" stroke-width="0.1"'
        if k == "line":
            o.append(f'<line x1="{it[2]:.2f}" y1="{it[3]:.2f}" x2="{it[4]:.2f}" y2="{it[5]:.2f}" {st}/>')
        elif k == "circle":
            o.append(f'<circle cx="{it[2]:.2f}" cy="{it[3]:.2f}" r="{it[4]:.2f}" {st}/>')
        elif k == "poly":
            pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in it[2])
            o.append(f'<{"polygon" if it[3] else "polyline"} points="{pts}" {st}/>')
        else:
            _, _, x, y, s, size, anchor = it
            o.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" fill="#000">{s}</text>')
    o.append("</svg>")
    return "\n".join(o)

def dxf(sh):
    o = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC",
         "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", "3"]
    for name, c in ACI.items():
        o += ["0", "LAYER", "2", name, "70", "0", "62", str(c), "6", "CONTINUOUS"]
    o += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    fy = lambda y: f"{sh.h - y:.3f}"                       # DXF y points up
    for it in sh.items:
        k, layer = it[0], it[1]
        head = ["8", layer, "62", str(ACI[layer])]
        if k == "line":
            o += ["0", "LINE", *head, "10", f"{it[2]:.3f}", "20", fy(it[3]), "30", "0",
                  "11", f"{it[4]:.3f}", "21", fy(it[5]), "31", "0"]
        elif k == "circle":
            o += ["0", "CIRCLE", *head, "10", f"{it[2]:.3f}", "20", fy(it[3]), "30", "0", "40", f"{it[4]:.3f}"]
        elif k == "poly":
            o += ["0", "POLYLINE", *head, "66", "1", "10", "0", "20", "0", "30", "0", "70", "1" if it[3] else "0"]
            for x, y in it[2]:
                o += ["0", "VERTEX", "8", layer, "10", f"{x:.3f}", "20", fy(y), "30", "0"]
            o += ["0", "SEQEND", "8", layer]
        else:
            _, _, x, y, s, size, anchor = it
            h = {"start": "0", "middle": "1", "end": "2"}[anchor]
            o += ["0", "TEXT", *head, "10", f"{x:.3f}", "20", fy(y), "30", "0", "40", f"{size * 0.72:.2f}",
                  "1", s.replace("→", "->").replace("←", "<-"), "72", h, "11", f"{x:.3f}", "21", fy(y), "31", "0"]
    o += ["0", "ENDSEC", "0", "EOF"]
    return "\n".join(o)

# ---------------------------------------------------------------- top plate
# positions in board mm, same as make_template.py (lots at x 160, gate at 10,120)
N, BAY_W, BAY_D, HEAD = 4, 55, 88, 12
A, B, GATE = (160, 10), (160, 220), (10, 120)
top = Sheet("top_plate", W, H)
top.rect("CUT", 0, 0, W, H)

def lot(name, ox, oy):
    a = name == "A"
    head_y, bay_y = (0, HEAD) if a else (BAY_D, 0)
    top.rect("SCORE", ox, oy, N * BAY_W + 10, BAY_D + HEAD)                     # lot outline
    top.line("SCORE", ox, oy + head_y + (HEAD if a else 0), ox + N * BAY_W + 10, oy + head_y + (HEAD if a else 0))
    for i in range(N + 1):
        x = ox + 5 + i * BAY_W
        top.line("SCORE", x, oy + bay_y, x, oy + bay_y + BAY_D)                 # bay lines
    for i in range(N):
        mid = ox + 5 + i * BAY_W + BAY_W / 2
        hy = oy + head_y + HEAD / 2
        top.rect("SCORE", mid - 21, hy - 3, 14, 6)                              # sensor place
        top.circle("CUT", mid - 1, hy, WIRE_R)                                  # sensor wires down
        top.circle("CUT", mid + 13, hy, PIX_R)                                  # bay light
        sy = oy + (bay_y + 8 if a else bay_y + BAY_D - 8)
        top.line("SCORE", ox + 5 + i * BAY_W + 8, sy, ox + 5 + (i + 1) * BAY_W - 8, sy)   # wheel stop
        top.text(mid, oy + (bay_y + BAY_D - 14 if a else bay_y + 30), f"{name}{i + 1}", 12)
    top.text(ox + N * BAY_W + 10 - 2, oy + (BAY_D + HEAD + 6 if a else -2.5), f"LOT {name}", 4.5, "end")

lot("A", *A)
lot("B", *B)

gx, gy = GATE
y0, mid, y1 = gy + 9, gy + 45, gy + 81                                          # lanes 36 mm each
top.line("SCORE", gx, y0, 160, y0); top.line("SCORE", gx, y1, 160, y1)
for x in range(gx, 160, 10):                                                    # dashed centre line
    top.line("SCORE", x, mid, x + 6, mid)
top.line("SCORE", gx + 60, mid, gx + 60, y1)                                    # stop line (entry lane)
top.text(gx + 4, y0 + 10, "← EXIT", 4.5, "start"); top.text(gx + 4, y1 - 5, "ENTRY →", 4.5, "start")
top.rect("SCORE", gx + 27, gy + 4.5 - 3, 14, 6); top.circle("CUT", gx + 48, gy + 4.5, WIRE_R)   # exit sensor
top.rect("SCORE", gx + 37, gy + 85.5 - 3, 14, 6); top.circle("CUT", gx + 58, gy + 85.5, WIRE_R)  # entry sensor
top.rect("SCORE", gx + 63, gy + 83, 23, 12); top.circle("CUT", gx + 92, gy + 89, WIRE_R)      # servo (SG90 body)
top.text(gx + 74.5, gy + 90, "SERVO", 2.8)
top.circle("CUT", gx + 105, gy + 4.5, PIX_R); top.text(gx + 105, gy + 15, "gate light", 2.8)  # gate light
CAMP = (148, 214)                                                               # camera post (cross 24 mm)
top.line("SCORE", CAMP[0] - 12, CAMP[1], CAMP[0] + 12, CAMP[1]); top.line("SCORE", CAMP[0], CAMP[1] - 12, CAMP[0], CAMP[1] + 12)
top.circle("CUT", 128, 214, WIRE_R); top.text(148, 232, "CAM post", 2.8)
# LCD stand: front plate along y = 80 from x 20 to 110, two side supports behind it
top.rect("SCORE", 20, 80, 90, T); top.line("SCORE", 27, 80 + T, 27, 110); top.line("SCORE", 103, 80 + T, 103, 110)
top.circle("CUT", 65, 95, LCD_R); top.text(65, 75, "LCD stand", 3.2)
top.text(275, 168, "AISLE", 6)
top.text(85, 322, "Smart Campus Parking · top plate", 3.5)

# ---------------------------------------------------------------- bottom plate
bot = Sheet("bottom_plate", W, H)
bot.rect("CUT", 0, 0, W, H)
bot.line("SCORE", 0, T, W, T); bot.line("SCORE", 0, H - T, W, H - T)            # inside faces of the walls
bot.line("SCORE", T, T, T, H - T); bot.line("SCORE", W - T, T, W - T, H - T)
bot.rect("SCORE", 20, 115, 165, 110); bot.line("SCORE", 20, 170, 185, 170)      # 2 breadboards
bot.text(102, 145, "BREADBOARD 1", 5); bot.text(102, 200, "BREADBOARD 2", 5); bot.text(102, 172 + 1.5, "ESP32-S3 across the join", 3.2)
bot.rect("SCORE", 20, 240, 80, 60); bot.text(60, 268, "POWER", 5); bot.text(60, 276, "DC socket, LD1117", 3)
POSTS = [(110, 45), (140, 290), (280, 165)]
for px, py in POSTS:
    bot.line("SCORE", px - 20, py, px + 20, py); bot.line("SCORE", px, py - 20, px, py + 20)
    bot.text(px + 4, py - 4, "post", 3, "start")
bot.text(8, 112, "cable opening in the left wall ↓", 3.2, "start")
bot.text(300, 322, "Smart Campus Parking · bottom plate", 3.5)

# ---------------------------------------------------------------- parts sheet
PW_, PH_ = 420, 300
par = Sheet("parts_sheet", PW_, PH_)
def cross_piece(x, y, w, h, slot_from_top, label):
    """Half of a slot-together cross: a w x h rectangle with a T-wide slot half way in."""
    s = T / 2
    if slot_from_top:
        pts = [(x, y), (x + w / 2 - s, y), (x + w / 2 - s, y + h / 2), (x + w / 2 + s, y + h / 2),
               (x + w / 2 + s, y), (x + w, y), (x + w, y + h), (x, y + h)]
    else:
        pts = [(x, y), (x + w, y), (x + w, y + h), (x + w / 2 + s, y + h), (x + w / 2 + s, y + h / 2),
               (x + w / 2 - s, y + h / 2), (x + w / 2 - s, y + h), (x, y + h)]
    par.poly("CUT", pts)
    if label: par.text(x + w / 2, y + h - 3 if slot_from_top else y + 6, label, 3)

y = 5
for i, lab in enumerate(["WALL front", "WALL back"]):                           # long walls 400 x 35
    par.rect("CUT", 10, y, W, WALL_H); par.text(210, y + 20, lab, 5); y += WALL_H + 5
SW = H - 2 * T                                                                  # short walls fit between
par.rect("CUT", 10, y, SW, WALL_H); par.text(10 + SW / 2, y + 20, "WALL right", 5); y += WALL_H + 5
n0 = 10 + (165 - T) - 60                                                        # left wall: 120 x 25 cable notch
par.poly("CUT", [(10, y), (10 + SW, y), (10 + SW, y + WALL_H), (n0 + 120, y + WALL_H), (n0 + 120, y + WALL_H - 25),
                 (n0, y + WALL_H - 25), (n0, y + WALL_H), (10, y + WALL_H)])
par.text(10 + SW / 2, y + 7, "WALL left (cable opening at the bottom)", 4); y += WALL_H + 8
# support posts: 3 crosses, 2 pieces each, 40 x 35
x = 10
for i in range(3):
    cross_piece(x, y, 40, WALL_H, True, f"post {i + 1}a"); x += 45
    cross_piece(x, y, 40, WALL_H, False, f"post {i + 1}b"); x += 50
# camera post: cross 24 x 80, 2 pieces
cross_piece(x, y, 24, 80, True, "cam a"); x += 29
cross_piece(x, y, 24, 80, False, "cam b"); x += 34
# second row: LCD plate 90 x 50 with 4 holes for the 16x2 LCD (75 x 31 mm, 3.2 mm), 2 supports, barrier arm
lx, ly = 10, y + 42
par.rect("CUT", lx, ly, 90, 50)
for dx in (-37.5, 37.5):
    for dy in (-15.5, 15.5):
        par.circle("CUT", lx + 45 + dx, ly + 25 + dy, 1.6)
par.text(lx + 45, ly + 27, "LCD plate", 4)
x2 = lx + 100                                                                   # 2 triangle supports, 30 x 45
for k in range(2):
    par.poly("CUT", [(x2, ly), (x2, ly + 45), (x2 + 30, ly + 45)]); x2 += 38
par.text(lx + 134, ly + 53, "LCD supports", 3)
par.rect("CUT", 200, ly, 55, 8); par.circle("CUT", 205, ly + 4, 1.0); par.text(227, ly + 15, "barrier arm", 3)
par.text(PW_ - 10, PH_ - 5, "Smart Campus Parking · parts sheet", 3.5, "end")

SHEETS = [top, bot, par]
for sh in SHEETS:
    (HERE / f"{sh.name}.svg").write_text(svg(sh), encoding="utf-8")
    (HERE / f"{sh.name}.dxf").write_text(dxf(sh), encoding="ascii", errors="replace")

# ---------------------------------------------------------------- drawing for the shop (A4 landscape pages)
def count(sh, kind, layer="CUT", r=None):
    return sum(1 for it in sh.items if it[0] == kind and it[1] == layer and (r is None or abs(it[4] - r) < 0.01))

notes = f"""
<h1>Smart Campus Parking — laser-cut model board</h1>
<p class=s>Student project model (university senior project). 3 files, all in millimetres, scale 1:1.</p>
<table>
<tr><th>Material</th><td><b>Double-wall corrugated cardboard (BC flute), about {T} mm thick.</b> The slots and the short walls are drawn for {T} mm; if the cardboard is thicker or thinner, change them to match (see Slots).</td></tr>
<tr><th>Files</th><td><b>top_plate</b> 400 × 330 mm · <b>bottom_plate</b> 400 × 330 mm · <b>parts_sheet</b> {PW_} × {PH_} mm.
Each comes as SVG and DXF (same content). Quantity: 1 of each.</td></tr>
<tr><th>Colours / layers</th><td><span style="color:#f00">■ Red = CUT</span> (cut through) ·
<span style="color:#00f">■ Blue = SCORE</span> (light line on the surface, do not cut through) ·
■ Black = ENGRAVE (text, light). If engraving text is a problem, skip the black text.</td></tr>
<tr><th>Slots</th><td>The slot-together posts on the parts sheet have {T} mm slots. <b>Please set the slot width to the real
thickness of the cardboard</b> (same for the short walls: they are {H:.0f} − 2 × thickness long).</td></tr>
<tr><th>Holes</th><td>{count(top, "circle", r=PIX_R)} × 12 mm (light bullets push in, keep them snug) ·
{count(top, "circle", r=WIRE_R)} × 6 mm (wires) · 1 × 8 mm (display wires) on the top plate.
4 × 3.2 mm on the LCD plate, 1 × 2 mm on the arm.</td></tr>
<tr><th>Check</th><td>Top plate outside size must measure 400 × 330 mm. 12 mm holes: test one on a scrap first if possible.</td></tr>
</table>
<h2>How it goes together</h2>
<ol>
<li>Bottom plate on the table. Glue the 4 walls on its edges along the blue lines (the left wall has a cable opening at the bottom).</li>
<li>Slot each pair of post pieces into a cross (a into b) and glue them on the 3 "post" marks.</li>
<li>Top plate on the walls and posts: 35 mm gap for the wiring.</li>
<li>Camera post: slot "cam a" into "cam b", glue it on the "CAM post" mark. LCD plate stands on the "LCD stand" line with the 2 triangles behind it.</li>
</ol>
"""

def page(title, sh, scale):
    old = 'width="%smm" height="%smm"' % (sh.w, sh.h)
    new = 'width="%smm" height="%smm"' % (sh.w * scale, sh.h * scale)
    return ('<div class=p><h2>' + title + '</h2><div class=fig>' + svg(sh).replace(old, new) +
            '</div><p class=s>Shown at %d %%. Cut from the SVG/DXF file at 100 %%, not from this page.</p></div>' % round(scale * 100))

html = ("<!doctype html><meta charset=utf-8><title>Laser-cut model board</title><style>"
        "@page{size:297mm 210mm;margin:10mm}body{font-family:Segoe UI,Arial,sans-serif;font-size:10pt;color:#222}"
        ".p{page-break-before:always}h1{font-size:16pt;margin:0 0 2mm}h2{font-size:12pt;margin:3mm 0 2mm}"
        ".s{color:#666;font-size:8.5pt;margin:1mm 0}table{border-collapse:collapse;width:100%}"
        "th{text-align:left;width:35mm;vertical-align:top}th,td{border:0.2mm solid #bbb;padding:1.5mm 2mm}"
        ".fig{border:0.2mm solid #ddd}li{margin:1mm 0}</style>"
        + notes
        + page("Sheet 1 — top plate, 400 × 330 mm", top, 0.5)
        + page("Sheet 2 — bottom plate, 400 × 330 mm", bot, 0.5)
        + page(f"Sheet 3 — parts sheet, {PW_} × {PH_} mm", par, 0.5))
(HERE / "laser_cut_drawing.html").write_text(html, encoding="utf-8")

print("wrote:", ", ".join(f"{s.name}.svg/.dxf" for s in SHEETS), "+ laser_cut_drawing.html")
print("top plate holes:", count(top, "circle", r=PIX_R), "x 12 mm,", count(top, "circle", r=WIRE_R), "x 6 mm,",
      count(top, "circle", r=LCD_R), "x 8 mm")
