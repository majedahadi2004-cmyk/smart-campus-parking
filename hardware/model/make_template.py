"""Draw the model board template as cut-out pieces on 2 A4 sheets (1:64 cars).

Run with any Python 3: python make_template.py
Writes template_2xA4.html (2 A4 landscape pages) and wiring.md. Print the HTML
to PDF with Edge (see README), then print the PDF at 100% (actual size).

The pieces are glued onto a cardboard base of about 400 x 330 mm (top layer).
The ESP32 and power parts sit on a bottom cardboard layer 3-4 cm below (not
printed); every wire goes straight down its own hole and runs underneath to it.
The old one-piece A2 version is in a2_version/.
"""
from pathlib import Path

HERE = Path(__file__).parent
PW, PH = 297, 210                    # A4 landscape, mm
BOARD_W, BOARD_H = 400, 330          # cardboard base
N, BAY_W, BAY_D, HEAD = 4, 55, 88, 12
LOT_W, LOT_H = N * BAY_W + 10, BAY_D + HEAD          # 230 x 100
GATE_W, GATE_H, MARGIN, LANE = 150, 90, 9, 36        # two 36 mm lanes, 9 mm edges
DISP_W, DISP_H = 50, 30

# where each piece is glued on the cardboard (top-left corner, mm)
AT = {"A": (160, 10), "B": (160, 220), "gate": (10, 120), "display": (20, 75)}
HUB_LOCAL = (142, 4.5)               # main cable hole, on the gate piece
HUB = (AT["gate"][0] + HUB_LOCAL[0], AT["gate"][1] + HUB_LOCAL[1])
BAY_PINS = {"A1": "GPIO 4", "A2": "GPIO 5", "A3": "GPIO 6", "A4": "GPIO 7",          # ESP32-S3-N16R8 DevKit
            "B1": "GPIO 15", "B2": "GPIO 16", "B3": "GPIO 17", "B4": "GPIO 18"}
STOP_X, CAM = 60, (140, 85)          # gate piece: stop line, camera post (about 8 cm from the plate)
GATE_PARTS = {"entry": (58, 85.5), "exit": (48, 4.5), "servo": (72, 85), "cam": CAM,
              "light": (105, 4.5), "hub": HUB_LOCAL}

out = []
def add(s): out.append(s)
def text(x, y, s, size=3, anchor="start", weight="normal", fill="#111"):
    add(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}">{s}</text>')
def rect(x, y, w, h, fill="none", stroke="#111", sw=0.5, dash=None, rx=0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
def line(x1, y1, x2, y2, stroke="#111", sw=0.5, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
def drill(x, y, r=1.6):
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" stroke="#111" stroke-width="0.35"/>')
    line(x - r - 1.2, y, x + r + 1.2, y, sw=0.25); line(x, y - r - 1.2, x, y + r + 1.2, sw=0.25)
def led(x, y, num=None):
    add(f'<circle cx="{x}" cy="{y}" r="2.6" fill="#cfe9d8" stroke="#176b4b" stroke-width="0.5"/>')
    if num is not None: text(x, y + 1, num, 2.4, "middle", "bold", "#176b4b")
def ir(x, y, label=None, below=True):
    rect(x - 7, y - 3, 14, 6, fill="#fde7c8", stroke="#a85d00", sw=0.5, rx=1)
    text(x, y + 1, "IR", 2.5, "middle", "bold", "#a85d00")
    if label: text(x, y + (6 if below else -4.5), label, 2.2, "middle", fill="#a85d00")
def cut(w, h, title):
    rect(0, 0, w, h, stroke="#555", sw=0.3, dash="2 1.5")
    text(w - 1.5, -1.3, f"✂ {title}", 2.4, "end", fill="#777")
def group(x, y): add(f'<g transform="translate({x},{y})">')
def end(): add("</g>")
def scale_bar(x, y, mm):
    for i in range(mm // 10):
        rect(x + i * 10, y, 10, 2.5, fill="#111" if i % 2 == 0 else "#fff", sw=0.25)
    text(x, y + 6, "0", 2.4); text(x + mm, y + 6, f"{mm} mm", 2.4, "end")


def lot(name):
    """One lot: 4 bays and the head wall with a sensor, a light and a hole per bay."""
    a = name == "A"                   # Lot A opens downwards, Lot B upwards
    head_y, bay_y = (0, HEAD) if a else (BAY_D, 0)
    cut(LOT_W, LOT_H, f"LOT {name}: glue at {AT[name][0]}, {AT[name][1]} on the base")
    rect(0, head_y, LOT_W, HEAD, fill="#f6f1e7", stroke="#8a7a55", sw=0.4)
    for i in range(N + 1):
        line(5 + i * BAY_W, bay_y, 5 + i * BAY_W, bay_y + BAY_D, sw=1.2)
    for i in range(N):
        mid = 5 + i * BAY_W + BAY_W / 2
        text(mid, bay_y + (BAY_D - 14 if a else 26), f"{name}{i + 1}", 9, "middle", "bold", "#c4c4c4")
        hy = head_y + HEAD / 2
        ir(mid - 14, hy)
        drill(mid, hy)
        led(mid + 13, hy, (N - 1 - i) if a else N + 1 + i)          # chain: A4..A1, gate, B1..B4
        sy = bay_y + 8 if a else bay_y + BAY_D - 8                  # wheel stop
        line(5 + i * BAY_W + 8, sy, 5 + (i + 1) * BAY_W - 8, sy, stroke="#999", sw=0.7, dash="3 2")


def gate():
    cut(GATE_W, GATE_H, f"GATE: glue at {AT['gate'][0]}, {AT['gate'][1]}; right edge meets the aisle")
    y0, mid, y1 = MARGIN, MARGIN + LANE, MARGIN + 2 * LANE
    rect(0, y0, GATE_W, 2 * LANE, fill="#eeeeee", stroke="none")
    line(0, y0, GATE_W, y0, sw=0.7); line(0, y1, GATE_W, y1, sw=0.7)
    line(0, mid, GATE_W, mid, stroke="#999", sw=0.7, dash="6 4")
    text(4, y0 + 10, "← EXIT lane", 3.4, fill="#555"); text(4, y1 - 5, "ENTRY lane →", 3.4, fill="#555")
    line(STOP_X, mid, STOP_X, y1, sw=1.5); text(STOP_X - 1.5, mid + 5, "stop line", 2.4, "end")
    sx, sy = GATE_PARTS["servo"]
    rect(sx - 6, sy - 3.5, 12, 7, fill="#dfe8f7", stroke="#2456a6", rx=1)
    text(sx, sy + 1, "SERVO", 2.2, "middle", "bold", "#2456a6")
    line(sx, sy - 3.5, sx, mid, stroke="#2456a6", sw=1.8, dash="5 2.5")
    text(sx + 2, mid + 4, "arm (down)", 2.2, fill="#2456a6")
    ex, ey = GATE_PARTS["entry"]; ir(ex - 14, ey); drill(ex, ey); text(ex - 24, ey + 1, "entry", 2.2, "end", fill="#a85d00")
    xx, xy = GATE_PARTS["exit"]; ir(xx - 14, xy); drill(xx, xy); text(xx - 24, xy + 1, "exit", 2.2, "end", fill="#a85d00")
    cx, cy = CAM
    add(f'<path d="M{cx - 4},{cy - 2} L{STOP_X + 2},{mid + 3} L{STOP_X + 2},{y1 - 3} Z" fill="#2456a6" '
        'fill-opacity="0.07" stroke="#2456a6" stroke-width="0.25" stroke-dasharray="1.5 1.5"/>')
    rect(cx - 6, cy - 3.5, 12, 7, fill="#dfe8f7", stroke="#2456a6", rx=1)
    text(cx, cy + 1, "CAM", 2.4, "middle", "bold", "#2456a6")
    text(cx - 8, cy + 1, "post 6-8 cm", 2.2, "end", fill="#2456a6")
    lx, ly = GATE_PARTS["light"]; led(lx, ly, N); drill(lx + 6.5, ly); text(lx - 4, ly + 1, "gate light", 2.2, "end", fill="#176b4b")
    hx, hy = HUB_LOCAL; drill(hx, hy, 3.2); text(hx - 5, hy + 1, "main hole", 2.2, "end")


def display():
    cut(DISP_W, DISP_H, "DISPLAY base")
    rect(11, 4, 28, 16, fill="#f4f4f4", rx=1.5)
    text(25, 11, "16x2 LCD", 2.6, "middle", "bold"); text(25, 16, "on a stand", 2.3, "middle", fill="#555")
    drill(25, 25)
    text(DISP_W / 2, -5, f"glue at {AT['display'][0]}, {AT['display'][1]}", 2.2, "middle", fill="#777")


# ---- wire runs (cardboard coordinates) ----
def on(piece, x, y): return (AT[piece][0] + x, AT[piece][1] + y)
holes = {}
for i in range(N):
    mid = 5 + i * BAY_W + BAY_W / 2
    holes[f"A{i + 1}"] = on("A", mid, HEAD / 2)
    holes[f"B{i + 1}"] = on("B", mid, BAY_D + HEAD / 2)
g = {k: on("gate", *v) for k, v in GATE_PARTS.items()}
g["light"] = on("gate", GATE_PARTS["light"][0] + 6.5, GATE_PARTS["light"][1])
g["display"] = on("display", 25, 25)
def manhattan(a, b): return abs(a[0] - b[0]) + abs(a[1] - b[1])
runs, routes = [], []                          # (label, wires, mm, pin), (points, chain?)
IR3 = ["orange 3.3 V", "black GND", "yellow OUT"]
def home(label, pt, wires, pin):
    runs.append((label, wires, manhattan(pt, HUB), pin)); routes.append(([pt, (pt[0], HUB[1]), HUB], False))
for bay in sorted(holes):
    home(f"Bay {bay} sensor", holes[bay], IR3, BAY_PINS[bay])
home("Entry beam sensor", g["entry"], IR3, "GPIO 1")
home("Exit beam sensor", g["exit"], IR3, "GPIO 2")
home("Servo (barrier)", g["servo"], ["red 5 V", "black GND", "yellow signal"], "GPIO 12")
home("ESP32-CAM power", g["cam"], ["red 5 V", "black GND"], "power strip")
home("Spaces display (16x2 LCD, I2C)", g["display"], ["red 5 V", "black GND", "green SDA", "blue SCL"], "GPIO 8 (SDA), 9 (SCL)")
seq = [(f"A{i}", holes[f"A{i}"]) for i in range(N, 0, -1)] + [("gate light", g["light"])] + \
      [(f"B{i}", holes[f"B{i}"]) for i in range(1, N + 1)]
prev_name, prev = "controller", HUB
for name, pt in seq:
    runs.append((f"Light chain: {prev_name} to {name}", ["red 5 V", "black GND", "white DATA"], manhattan(prev, pt),
                 "GPIO 13 via 330 ohm" if prev == HUB else "-"))
    routes.append(([prev, (pt[0], prev[1]), pt], True))
    prev_name, prev = name, pt


def assembly(scale):
    """Small plan of the cardboard base: where each piece goes, and the wire routes underneath."""
    s = scale
    rect(0, 0, BOARD_W * s, BOARD_H * s, fill="#fff", stroke="#111", sw=0.4)
    rect(AT["gate"][0] * s + GATE_W * s, (AT["A"][1] + LOT_H) * s, (BOARD_W - 10 - AT["gate"][0] - GATE_W) * s,
         (AT["B"][1] - AT["A"][1] - LOT_H) * s, fill="#eeeeee", stroke="none")
    text((AT["A"][0] + LOT_W / 2) * s, 167 * s, "aisle (draw on the base)", 2.2, "middle", fill="#777")
    for key, (w, h) in {"A": (LOT_W, LOT_H), "B": (LOT_W, LOT_H), "gate": (GATE_W, GATE_H), "display": (DISP_W, DISP_H)}.items():
        x, y = AT[key]
        rect(x * s, y * s, w * s, h * s, fill="#f6f1e7" if key in "AB" else "#eef3fb", stroke="#555", sw=0.3)
        text((x + w / 2) * s, (y + h / 2) * s + 1, {"A": "LOT A", "B": "LOT B", "gate": "GATE", "display": "DISPLAY"}[key],
             2.6, "middle", "bold", "#555")
    for pts, chain in routes:
        d = " ".join(f"{'M' if k == 0 else 'L'}{x * s:.1f},{y * s:.1f}" for k, (x, y) in enumerate(pts))
        add(f'<path d="{d}" fill="none" stroke="{"#176b4b" if chain else "#7b3fa0"}" stroke-width="0.35" '
            f'stroke-dasharray="{"0.6 0.8" if chain else "1.5 0.8"}"/>')
    add(f'<circle cx="{HUB[0] * s}" cy="{HUB[1] * s}" r="1.4" fill="#111"/>')


def page(n, body):
    return (f'<div class=p><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PW} {PH}" width="{PW}mm" height="{PH}mm" '
            f'font-family="Segoe UI, Arial, sans-serif">{body}</svg></div>')

# sheet 1: Lot A, gate, display base, title block
out.clear()
group(10, 8); lot("A"); end()
group(10, 114); gate(); end()
group(176, 122); display(); end()
x0 = 176
text(x0, 162, "Smart Campus Parking · model board", 4, weight="bold")
text(x0, 168, "Sheet 1 of 2 · 1:64 cars · print at 100% (actual size)", 2.8)
scale_bar(x0, 172, 100)
text(x0, 183, "Check the bar with a ruler before cutting.", 2.4, fill="#555")
ir(x0 + 7, 189); text(x0 + 17, 190, "IR sensor (FC-51)", 2.6)
led(x0 + 7, 196, 0); text(x0 + 17, 197, "light (WS2812B), number = chain order", 2.6)
drill(x0 + 7, 203); text(x0 + 17, 204, "drill: wire goes down to the lower layer", 2.6)
text(248, 20, "Lot B and the layout", 2.6, fill="#555"); text(248, 25, "are on sheet 2.", 2.6, fill="#555")
sheet1 = "\n".join(out)

# sheet 2: Lot B, controller, assembly plan
out.clear()
group(10, 8); lot("B"); end()
S = 0.27
group(10, 112); assembly(S); end()
notes = ["Sheet 2 of 2: Lot B and where everything goes", "",
         f"Layout (left): the cardboard base, about {BOARD_W // 10} x {BOARD_H // 10} cm (top layer).",
         "Glue each piece at its \"glue at\" position: mm from the base's top-left corner.",
         "Draw the aisle on the base between the two lots.", "",
         "Every wire goes straight down its own hole to the bottom layer",
         "and runs underneath to the main hole (black dot).",
         "Purple: sensor, servo, camera and display wires. Green: light chain.", "",
         "The ESP32, power strip, DC jack, capacitor and 3.3 V regulator are not printed:",
         "they sit on the bottom layer (same size, 3-4 cm below on spacers),",
         "under the main hole. Wire list and pins: wiring.md and README.md."]
for k, t in enumerate(notes):
    text(128, 118 + k * 5.2, t, 3.2 if k == 0 else 2.7, weight="bold" if k == 0 else "normal", fill="#111" if k == 0 else "#444")
scale_bar(248, 14, 40)
sheet2 = "\n".join(out)

(HERE / "template_2xA4.html").write_text(
    "<!doctype html><meta charset=utf-8><title>Model board: 2 A4 sheets</title><style>"
    "@page{size:297mm 210mm;margin:0}body{margin:0}.p{width:297mm;height:210mm;page-break-after:always;overflow:hidden}"
    "svg{display:block}</style>" + page(1, sheet1) + page(2, sheet2), encoding="utf-8")

# wire list
SLACK = 40 + 100      # down to the lower layer, up to the terminals, plus spare
def cutlen(mm): return int(-(-(mm + SLACK) // 50) * 50)
tot, rows_md = {}, []
for n, (label, wires, mm, pin) in enumerate(runs, 1):
    L = cutlen(mm)
    for w in wires:
        tot[w.split()[0]] = tot.get(w.split()[0], 0) + L
    rows_md.append(f"| {n} | {label} | {', '.join(wires)} | {L // 10} cm | {pin} |")
md = ["# Wire list (2 x A4 board)", "", "Generated by `make_template.py`. Do not edit by hand.", "",
      "Each length is the straight route under the board (along and across, as on the layout on sheet 2) plus 14 cm",
      "(down to the lower layer, up to the terminals, and spare), rounded up to 5 cm. Cut each run as one bundle,",
      "twist or tape it, and label both ends with its number.", "",
      "| # | Run | Wires (colour, job) | Length each | ESP32 side |", "|---|---|---|---|---|", *rows_md, "",
      "Every 5 V, 3.3 V and GND wire goes to the power strip, not to the ESP32 pins.", "",
      "## Wire needed", "", "| Colour | Total |", "|---|---|",
      *[f"| {c} | {v / 1000:.1f} m |" for c, v in sorted(tot.items(), key=lambda kv: -kv[1])], "",
      f"Total {sum(tot.values()) / 1000:.1f} m of 22 AWG solid-core wire. If a colour runs out, use another and write it on the label.", ""]
(HERE / "wiring.md").write_text("\n".join(md), encoding="utf-8")
print(f"template_2xA4.html (2 pages), wiring.md ({len(runs)} runs, {sum(tot.values()) / 1000:.1f} m)")
