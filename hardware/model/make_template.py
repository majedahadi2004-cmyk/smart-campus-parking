"""Draw the printable model board template (1:64 cars, A2 sheet 594 x 420 mm).

Run with any Python 3: python make_template.py
Writes board.svg, template_full.html (one A2 page) and template_a4.html
(the same drawing split over A4 pages with overlap), then print them to PDF
with Edge headless (see README in this folder).
"""
from math import ceil
from pathlib import Path

HERE = Path(__file__).parent
W, H = 594, 420                 # A2 landscape, mm
BAY_W, BAY_D = 55, 95           # one 1:64 car is about 75 x 32 mm
HEAD = 15                       # head wall behind the bays (sensors, LEDs)
X0 = 230                        # left edge of the first bay
ROAD_Y0, ROAD_Y1 = 160, 260     # exit lane 160-210, entry lane 210-260
A_HEAD_Y, A_BAY_Y = 25, 40      # Lot A: head wall, bays (open downwards)
AISLE_Y0, AISLE_Y1 = 135, 285
B_BAY_Y, B_HEAD_Y = 285, 380    # Lot B: bays (open upwards), head wall
N = 4                           # bays per lot (8 in total)
ELEC_X = 470                    # controller area starts here
HUB = (ELEC_X + 20, 205)        # main cable hole (all wires come up here)
TRUNK_X = 462                   # wires run down this line under the board
BAY_PINS = {"A1": "GPIO 34", "A2": "GPIO 35", "A3": "GPIO 36", "A4": "GPIO 39",
            "B1": "GPIO 32", "B2": "GPIO 33", "B3": "GPIO 25", "B4": "GPIO 26"}

out = []
def add(s): out.append(s)
def text(x, y, s, size=4.5, anchor="start", weight="normal", fill="#111"):
    add(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
        f'font-weight="{weight}" fill="{fill}">{s}</text>')
def rect(x, y, w, h, fill="none", stroke="#111", sw=0.6, dash=None, rx=0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{sw}"{d}/>')
def line(x1, y1, x2, y2, stroke="#111", sw=0.6, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
def drill(x, y, r=2.5, label=None):
    """Hole for a wire or a part: circle with a cross."""
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" stroke="#111" stroke-width="0.4"/>')
    line(x - r - 1.5, y, x + r + 1.5, y, sw=0.3); line(x, y - r - 1.5, x, y + r + 1.5, sw=0.3)
    if label: text(x + r + 2, y + 1.5, label, 3)
def led(x, y, label):
    add(f'<circle cx="{x}" cy="{y}" r="3" fill="#cfe9d8" stroke="#176b4b" stroke-width="0.6"/>')
    if label.startswith("pixel"):
        text(x + 4.5, y + 1, label.split()[1], 2.8, fill="#176b4b")
    else:
        text(x, y + 8, label, 2.8, "middle", fill="#176b4b")
def ir(x, y, label, vertical=True):
    w, h = (14, 6) if not vertical else (6, 14)
    rect(x - w / 2, y - h / 2, w, h, fill="#fde7c8", stroke="#a85d00", sw=0.6, rx=1)
    text(x, y + 1.2, "IR", 2.8, "middle", "bold", "#a85d00")
    if label: text(x, y + h / 2 + 4, label, 2.6, "middle", fill="#a85d00")
def arrow(x1, y1, x2, y2):
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#777" stroke-width="1.2" marker-end="url(#ah)"/>')

add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}mm" height="{H}mm" '
    'font-family="Segoe UI, Arial, sans-serif">')
add('<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4" markerHeight="4" orient="auto">'
    '<path d="M0,0 L10,5 L0,10 z" fill="#777"/></marker></defs>')
rect(0, 0, W, H, fill="#fff", sw=0.8)

# driving surface: road into the aisle (light grey saves ink)
add(f'<path d="M0,{ROAD_Y0} H{X0} V{AISLE_Y0} H{X0 + N * BAY_W + 10} V{AISLE_Y1} H{X0} V{ROAD_Y1} H0 Z" '
    'fill="#eeeeee" stroke="none"/>')
line(0, (ROAD_Y0 + ROAD_Y1) / 2, X0 - 5, (ROAD_Y0 + ROAD_Y1) / 2, stroke="#999", sw=0.8, dash="8 6")
line(0, ROAD_Y0, X0, ROAD_Y0, sw=0.8); line(0, ROAD_Y1, X0, ROAD_Y1, sw=0.8)
text(8, ROAD_Y0 + 28, "EXIT lane", 5, fill="#555"); arrow(70, ROAD_Y0 + 35, 20, ROAD_Y0 + 35)
text(8, ROAD_Y1 - 15, "ENTRY lane", 5, fill="#555"); arrow(20, ROAD_Y1 - 8, 70, ROAD_Y1 - 8)
arrow(X0 + 2.5 * BAY_W, AISLE_Y0 + 40, X0 + 2.5 * BAY_W - 40, AISLE_Y0 + 40)
arrow(X0 + 1.5 * BAY_W, AISLE_Y1 - 40, X0 + 1.5 * BAY_W + 40, AISLE_Y1 - 40)
text(X0 + 2 * BAY_W, (AISLE_Y0 + AISLE_Y1) / 2 + 2, "AISLE", 6, "middle", "bold", "#999")

# gate: stop line, barrier, sensors, camera, signal light, display
stop_x = 125
line(stop_x, 210, stop_x, ROAD_Y1, sw=1.6)
text(stop_x - 2, 207, "stop line", 3, "end")
px, py = 135, ROAD_Y1 + 6                       # servo pivot just outside the entry lane
rect(px - 6, py - 5, 12, 10, fill="#dfe8f7", stroke="#2456a6", rx=1)
text(px, py + 12, "SERVO (barrier pivot)", 3, "middle", fill="#2456a6")
line(px, py - 5, px, 205, stroke="#2456a6", sw=2.2, dash="6 3")
text(px + 3, 222, "arm (closed)", 3, fill="#2456a6")
ir(92, ROAD_Y1 + 8, "ENTRY beam (car at gate)", vertical=False)
ir(92, ROAD_Y0 - 8, "EXIT beam", vertical=False)
cx, cy = 185, ROAD_Y1 + 10                      # ESP32-CAM pole looks back at the car
add(f'<path d="M{cx},{cy - 4} L{stop_x - 30},{212} L{stop_x - 30},{ROAD_Y1 - 2} Z" fill="#2456a6" fill-opacity="0.07" stroke="#2456a6" stroke-width="0.3" stroke-dasharray="2 2"/>')
rect(cx - 7, cy - 4, 14, 9, fill="#dfe8f7", stroke="#2456a6", rx=1)
text(cx, cy + 1.6, "CAM", 3, "middle", "bold", "#2456a6")
text(cx, cy + 10, "ESP32-CAM on a 6-8 cm post,", 2.8, "middle", fill="#2456a6")
text(cx, cy + 14, "8-12 cm from the plate", 2.8, "middle", fill="#2456a6")
led(160, ROAD_Y0 - 10, f"gate light (pixel {N})")
rect(20, ROAD_Y1 + 30, 70, 30, fill="#f4f4f4", rx=2)
text(55, ROAD_Y1 + 41, "SPACES DISPLAY", 3.6, "middle", "bold")
text(55, ROAD_Y1 + 48, "A: 2 free  B: 3 free", 3.2, "middle")
text(55, ROAD_Y1 + 55, "OLED 0.96 in. on a stand", 2.6, "middle", fill="#555")
drill(55, ROAD_Y1 + 66, 2.5, "wires")


# bays
def lot(name, head_y, bay_y, opens_down, first_pixel):
    rect(X0 - 5, head_y, N * BAY_W + 10, HEAD, fill="#f6f1e7", stroke="#8a7a55", sw=0.5)
    text(X0 - 8, head_y + HEAD / 2 + 1.6, "head wall", 2.8, "end", fill="#8a7a55")
    for i in range(N):
        x = X0 + i * BAY_W
        line(x, bay_y, x, bay_y + BAY_D, sw=1.4)
        mid = x + BAY_W / 2
        text(mid, bay_y + (BAY_D - 12 if opens_down else 18), f"{name}{i + 1}", 9, "middle", "bold", "#bbb")
        hy = head_y + HEAD / 2
        ir(mid - 12, hy, None)
        # light chain runs A4 -> A1, then the gate light, then B1 -> B4
        led(mid + 12, hy, f"pixel {(N - 1 - i) if name == 'A' else first_pixel + i}")
        sy = bay_y + 8 if opens_down else bay_y + BAY_D - 8      # wheel stop
        line(x + 8, sy, x + BAY_W - 8, sy, stroke="#999", sw=0.8, dash="3 2")
        drill(mid, head_y if opens_down else head_y + HEAD, 1.6)
    line(X0 + N * BAY_W, bay_y, X0 + N * BAY_W, bay_y + BAY_D, sw=1.4)
    text(X0 - 8, bay_y + BAY_D / 2, f"LOT {name}", 6, "end", "bold")
lot("A", A_HEAD_Y, A_BAY_Y, True, 0)
lot("B", B_HEAD_Y, B_BAY_Y, False, N + 1)

# controller area: parts drawn at about real size (seen from above)
rect(ELEC_X, 25, W - ELEC_X - 10, 255, fill="none", stroke="#555", dash="4 3")
text(ELEC_X + 5, 34, "CONTROLLER AREA", 4.2, weight="bold")
text(ELEC_X + 5, 40, "parts at about real size; mount on top or under the board", 2.6, fill="#555")
rect(ELEC_X + 8, 48, 62, 78, fill="#f4f4f4", rx=2)
for k in range(19):
    for xx in (ELEC_X + 10, ELEC_X + 63):
        add(f'<rect x="{xx}" y="{50 + k * 4}" width="5" height="3" fill="#a9d3a9" stroke="#3a6b3a" stroke-width="0.2"/>')
rect(ELEC_X + 25, 58, 28, 55, fill="#dfe8f7", stroke="#2456a6", rx=1)
text(ELEC_X + 39, 84, "ESP32", 3.6, "middle", "bold", "#2456a6")
text(ELEC_X + 39, 89, "DevKit", 3, "middle", fill="#2456a6")
text(ELEC_X + 39, 122, "on a screw-terminal board", 2.6, "middle")
rect(ELEC_X + 78, 48, 24, 78, fill="#f4f4f4", rx=2)
for k, (lab, col) in enumerate([("5V", "#c62828"), ("5V", "#c62828"), ("3V3", "#ef8c00"), ("3V3", "#ef8c00"),
                                ("GND", "#111"), ("GND", "#111"), ("GND", "#111")]):
    add(f'<circle cx="{ELEC_X + 84}" cy="{55 + k * 10}" r="2.6" fill="#ddd" stroke="{col}" stroke-width="0.8"/>')
    text(ELEC_X + 88.5, 56.2 + k * 10, lab, 3, fill=col)
text(ELEC_X + 90, 131, "power strip", 2.6, "middle")
rect(ELEC_X + 8, 140, 40, 22, fill="#f4f4f4", rx=2)
text(ELEC_X + 28, 150, "DC jack", 3.2, "middle", "bold"); text(ELEC_X + 28, 156, "5 V 3 A in", 2.8, "middle")
add(f'<circle cx="{ELEC_X + 62}" cy="151" r="6" fill="#f4f4f4" stroke="#111" stroke-width="0.5"/>')
text(ELEC_X + 62, 152.2, "C", 3.2, "middle", "bold"); text(ELEC_X + 62, 162, "1000 uF", 2.6, "middle")
drill(HUB[0], HUB[1], 5)
text(HUB[0] + 9, HUB[1] + 1.5, "main cable hole", 3)
for i, t in enumerate(["Every wire comes up through this hole.", "Label both ends with its run number",
                       "from wiring.md.", "Colours: red 5 V, orange 3.3 V, black GND,",
                       "yellow signal, white light data,", "green SDA, blue SCL."]):
    text(ELEC_X + 5, 228 + i * 6, t, 2.9)

# wire routes under the board
ROUTE, CHAIN = "#7b3fa0", "#176b4b"
TOP_Y, BOTTOM_Y = 12, 408          # wires from the gate run along the board edges
runs = []                          # (label, wires, length mm, ESP32 side)
def plen(pts): return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:]))
def draw(pts, colour, dash):
    d = " ".join(f"{'M' if k == 0 else 'L'}{x},{y}" for k, (x, y) in enumerate(pts))
    add(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="0.9" stroke-dasharray="{dash}" stroke-opacity="0.85"/>')
def home_run(label, hole, via_y, wires, pin):
    x, y = hole
    pts = [hole] + ([(x, via_y), (TRUNK_X, via_y)] if via_y is not None else [(TRUNK_X, y)]) + [(TRUNK_X, HUB[1]), HUB]
    draw(pts, ROUTE, "4 2")
    runs.append((label, wires, plen(pts), pin))

bay_holes = {}
for i in range(N):
    mid = X0 + i * BAY_W + BAY_W / 2
    bay_holes[f"A{i + 1}"] = (mid, A_HEAD_Y)
    bay_holes[f"B{i + 1}"] = (mid, B_HEAD_Y + HEAD)
gate = {"entry": (104, ROAD_Y1 + 8), "exit": (104, ROAD_Y0 - 8), "servo": (145, ROAD_Y1 + 6),
        "cam": (197, ROAD_Y1 + 10), "light": (170, ROAD_Y0 - 16), "display": (55, ROAD_Y1 + 66)}
for k in ("entry", "exit", "servo", "cam", "light"):
    drill(*gate[k], 1.6)

IR3 = ["orange 3.3 V", "black GND", "yellow OUT"]
for bay in sorted(bay_holes):
    home_run(f"Bay {bay} sensor", bay_holes[bay], None, IR3, BAY_PINS.get(bay, "spare input"))
home_run("Entry beam sensor", gate["entry"], BOTTOM_Y, IR3, "GPIO 27")
home_run("Exit beam sensor", gate["exit"], TOP_Y, IR3, "GPIO 14")
home_run("Servo (barrier)", gate["servo"], BOTTOM_Y, ["red 5 V", "black GND", "yellow signal"], "GPIO 13")
home_run("ESP32-CAM power", gate["cam"], BOTTOM_Y, ["red 5 V", "black GND"], "power strip")
home_run("Spaces display (OLED)", gate["display"], BOTTOM_Y,
         ["orange 3.3 V", "black GND", "green SDA", "blue SCL"], "GPIO 21 (SDA), 22 (SCL)")

# light chain: controller -> A4 ... A1 -> gate light -> B1 ... B4 (pixel 0, 1, 2 ...)
seq = [(f"A{i}", bay_holes[f"A{i}"]) for i in range(N, 0, -1)] + [("gate light", gate["light"])] + \
      [(f"B{i}", bay_holes[f"B{i}"]) for i in range(1, N + 1)]
prev_name, prev = "controller", HUB
for name, pt in seq:
    if prev == HUB:
        pts = [HUB, (TRUNK_X + 3, HUB[1]), (TRUNK_X + 3, pt[1] - 4), (pt[0], pt[1] - 4), pt]
    elif prev[1] == pt[1]:
        off = -4 if pt[1] < H / 2 else 4
        pts = [prev, (prev[0], pt[1] + off), (pt[0], pt[1] + off), pt]
    elif name.startswith("B"):
        pts = [prev, (prev[0] + 4, prev[1]), (prev[0] + 4, BOTTOM_Y + 4), (pt[0], BOTTOM_Y + 4), pt]
    else:
        pts = [prev, (prev[0], TOP_Y + 4), (pt[0], TOP_Y + 4), pt]
    draw(pts, CHAIN, "1 1.5")
    runs.append((f"Light chain: {prev_name} to {name}", ["red 5 V", "black GND", "white DATA"], plen(pts),
                 "GPIO 16 via 330 ohm" if prev == HUB else "-"))
    prev_name, prev = name, pt

# title block, scale bar, legend
rect(ELEC_X, 290, W - ELEC_X - 10, 105, fill="#fff", stroke="#111")
text(ELEC_X + 5, 300, "Smart Campus Parking", 4.6, weight="bold")
text(ELEC_X + 5, 307, "Model board template v2", 3.6)
text(ELEC_X + 5, 313, f"{2 * N} bays (Lot A {N}, Lot B {N}), one gate", 3.2)
text(ELEC_X + 5, 319, "Cars 1:64 (about 75 x 32 mm)", 3.2)
text(ELEC_X + 5, 325, "Sheet A2, 594 x 420 mm, print at 100%", 3.2)
text(ELEC_X + 5, 331, "Bay 55 x 95 mm, lane 50 mm", 3.2)
sb_y = 337
for i in range(10):
    rect(ELEC_X + 5 + i * 10, sb_y, 10, 3, fill="#111" if i % 2 == 0 else "#fff", sw=0.3)
text(ELEC_X + 5, sb_y + 7, "0", 2.8); text(ELEC_X + 105, sb_y + 7, "100 mm", 2.8, "end")
text(ELEC_X + 5, sb_y + 11.5, "Check this bar with a ruler after printing.", 2.6, fill="#555")
ir(ELEC_X + 10, 357, None, vertical=False); text(ELEC_X + 20, 358.2, "IR sensor (FC-51)", 3)
led(ELEC_X + 10, 365, ""); text(ELEC_X + 20, 366.2, "light: WS2812B pixel (number = chain order)", 3)
drill(ELEC_X + 10, 373, 2, None); text(ELEC_X + 20, 374.2, "hole for wires", 3)
line(ELEC_X + 5, 381, ELEC_X + 15, 381, stroke=ROUTE, sw=0.9, dash="4 2"); text(ELEC_X + 20, 382.2, "wire route (under the board)", 3)
line(ELEC_X + 5, 388, ELEC_X + 15, 388, stroke=CHAIN, sw=0.9, dash="1 1.5"); text(ELEC_X + 20, 389.2, "light chain (pixel to pixel)", 3)
add("</svg>")

svg = "\n".join(out)
(HERE / "board.svg").write_text(svg, encoding="utf-8")

# one A2 page
(HERE / "template_full.html").write_text(
    f"<!doctype html><meta charset=utf-8><title>Model board A2</title>"
    f"<style>@page{{size:{W}mm {H}mm;margin:0}}body{{margin:0}}svg{{display:block}}</style>{svg}",
    encoding="utf-8")

# A4 landscape tiles, 10 mm overlap, each tile labelled
TW, TH, OV = 277, 190, 10
cols, rows = ceil((W - OV) / (TW - OV)), ceil((H - OV) / (TH - OV))
xs = [round(i * (W - TW) / (cols - 1), 1) for i in range(cols)]
ys = [round(j * (H - TH) / (rows - 1), 1) for j in range(rows)]
inner = svg.split(">", 1)[1].rsplit("</svg>", 1)[0]
pages = []
for r, y in enumerate(ys):
    for c, x in enumerate(xs):
        pages.append(
            f'<div class=p><svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {TW} {TH}" '
            f'width="{TW}mm" height="{TH}mm" font-family="Segoe UI, Arial, sans-serif">{inner}</svg>'
            f'<div class=l>Tile row {r + 1} col {c + 1} of {rows} x {cols}. Board x {x}-{x + TW} mm, '
            f'y {y}-{y + TH} mm. Overlap the next tile on matching lines; print at 100% (no fit to page).</div></div>')
(HERE / "template_a4.html").write_text(
    "<!doctype html><meta charset=utf-8><title>Model board A4 tiles</title><style>"
    "@page{size:297mm 210mm;margin:0}body{margin:0;font-family:Segoe UI,Arial,sans-serif}"
    ".p{width:297mm;height:210mm;padding:6mm 10mm;box-sizing:border-box;page-break-after:always}"
    ".p svg{display:block;outline:0.3mm solid #999}.l{font-size:8pt;color:#555;margin-top:2mm}</style>"
    + "".join(pages), encoding="utf-8")

# wire list
SLACK = 60 + 100      # down through the board and up to the terminals, plus spare
def cut(mm): return int(-(-(mm + SLACK) // 50) * 50)
tot, rows_md = {}, []
for n, (label, wires, mm, pin) in enumerate(runs, 1):
    L = cut(mm)
    for w in wires:
        tot[w.split()[0]] = tot.get(w.split()[0], 0) + L
    rows_md.append(f"| {n} | {label} | {', '.join(wires)} | {L // 10} cm | {pin} |")
md = ["# Wire list", "", "Generated by `make_template.py` from the wire routes on the template. Do not edit by hand.", "",
      "Each length is the route on the template plus 16 cm (down through the board, up to the terminals, and spare),",
      "rounded up to 5 cm. Cut each run as one bundle, twist or tape it, and label both ends with its number.", "",
      "| # | Run | Wires (colour, job) | Length each | ESP32 side |", "|---|---|---|---|---|", *rows_md, "",
      "Every 5 V, 3.3 V and GND wire goes to the power strip, not to the ESP32 pins.", "",
      "## Wire to buy", "", "| Colour | Total |", "|---|---|",
      *[f"| {c} | {v / 1000:.1f} m |" for c, v in sorted(tot.items(), key=lambda kv: -kv[1])], "",
      f"Total {sum(tot.values()) / 1000:.1f} m. Buy a 22 AWG solid-core hook-up wire kit (6 colours, about 7-10 m"
      " each) and an extra roll of any colour needing more than that: "
      + (", ".join(f"{c} ({v / 1000:.0f} m)" for c, v in tot.items() if v > 7000) or "none") + "."
      " If a colour is missing, use another and write it on the label.", ""]
(HERE / "wiring.md").write_text("\n".join(md), encoding="utf-8")
print(f"board.svg, template_full.html, template_a4.html ({rows * cols} A4 pages), "
      f"wiring.md ({len(runs)} runs, {sum(tot.values()) / 1000:.1f} m)")
