"""Draws erd.svg (crow's-foot notation) from the live Supabase schema, 1 Dec 2026.
Updated 8 Dec 2026: every relationship line labelled; permit_type enum; lot name unique."""

from pathlib import Path

W, H = 720, 650
ROW, HEAD, PAD, BOXW = 17, 24, 6, 200

TABLES = {
    # name: (x, y, external?, [(tag, column, type)])
    "auth.users": (20, 20, True, [("PK", "id", "uuid"), ("", "email", "text"), ("", "encrypted_password", "bcrypt hash")]),
    "profiles": (20, 150, False, [("PK FK", "user_id", "uuid"), ("", "display_name", "text"), ("", "role", "staff_role"), ("", "is_active", "boolean")]),
    "visitor_passes": (20, 330, False, [("PK", "id", "uuid"), ("", "plate_number", "text"), ("", "valid_from", "timestamptz"), ("", "valid_until", "timestamptz"), ("FK", "host_id", "uuid")]),
    "vehicles": (260, 20, False, [("PK", "id", "uuid"), ("", "plate_number", "text"), ("FK", "owner_id", "uuid"), ("", "created_at", "timestamptz")]),
    "vehicle_permits": (260, 170, False, [("PK", "id", "uuid"), ("FK", "vehicle_id", "uuid"), ("", "permit_type", "permit_type"), ("", "status", "permit_status"), ("", "valid_from", "date"), ("", "valid_until", "date")]),
    "gate_events": (260, 360, False, [("PK", "id", "uuid"), ("", "plate_number", "text"), ("FK", "lot_id", "uuid"), ("", "decision", "gate_decision"), ("", "confidence", "numeric"), ("", "decision_reason", "text"), ("", "occurred_at", "timestamptz"), ("FK", "vehicle_id", "uuid"), ("FK", "permit_id", "uuid"), ("FK", "visitor_pass_id", "uuid"), ("", "photo_path", "text")]),
    "parking_lots": (500, 20, False, [("PK", "id", "uuid"), ("UQ", "name", "text"), ("", "capacity", "int"), ("", "occupied_count", "int"), ("", "is_active", "boolean")]),
    "sensor_events": (500, 190, False, [("PK", "id", "uuid"), ("FK", "lot_id", "uuid"), ("", "event_type", "sensor_direction"), ("", "created_at", "timestamptz")]),
    "security_reviews": (500, 380, False, [("PK", "id", "uuid"), ("FK", "gate_event_id", "uuid"), ("FK", "reviewer_id", "uuid"), ("", "final_decision", "review_outcome"), ("", "notes", "text"), ("", "reviewed_at", "timestamptz")]),
}

# (points, start end-type, finish end-type, label, label position)
#  end types: "one" ||, "zero_one" o|, "zero_many" o<
RELS = [
    ([(120, 99), (120, 150)], "one", "zero_one", "has profile", (126, 128)),
    ([(220, 190), (240, 190), (240, 70), (260, 70)], "zero_one", "zero_many", "owns", (244, 132)),
    ([(120, 246), (120, 330)], "one", "zero_many", "hosts", (126, 292)),
    ([(360, 116), (360, 170)], "one", "zero_many", "holds", (366, 146)),
    ([(360, 300), (360, 360)], "zero_one", "zero_many", "matched", (366, 334)),
    ([(220, 390), (260, 390)], "zero_one", "zero_many", "matched", (223, 405)),
    ([(460, 95), (476, 95), (476, 395), (460, 395)], "zero_one", "zero_many", "matched", (464, 215, 90)),
    ([(500, 110), (490, 110), (490, 450), (460, 450)], "zero_one", "zero_many", "records", (494, 340)),
    ([(600, 133), (600, 190)], "one", "zero_many", "counts", (606, 165)),
    ([(460, 480), (500, 480)], "one", "zero_one", "reviewed", (463, 496)),
    ([(20, 215), (8, 215), (8, 618), (600, 618), (600, 491)], "zero_one", "zero_many", "decides", (300, 612)),
]


def height(cols):
    return HEAD + len(cols) * ROW + PAD


def box(name, x, y, external, cols):
    h = height(cols)
    out = []
    dash = ' stroke-dasharray="5 3"' if external else ""
    head = "#55626a" if external else "#0c3324"
    out.append(f'<rect x="{x}" y="{y}" width="{BOXW}" height="{h}" rx="5" fill="#fff" stroke="{head}" stroke-width="1.4"{dash}/>')
    out.append(f'<path d="M{x} {y + 5} a5 5 0 0 1 5 -5 h{BOXW - 10} a5 5 0 0 1 5 5 v{HEAD - 5} h-{BOXW} z" fill="{head}"/>')
    out.append(f'<text x="{x + 8}" y="{y + 16}" class="tn">{name}</text>')
    if external:
        out.append(f'<text x="{x + BOXW - 8}" y="{y + 16}" class="ext" text-anchor="end">Supabase Auth</text>')
    for i, (tag, col, typ) in enumerate(cols):
        ry = y + HEAD + i * ROW + 13
        if i % 2:
            out.append(f'<rect x="{x + 1}" y="{y + HEAD + i * ROW + 1}" width="{BOXW - 2}" height="{ROW}" fill="#f6f9f7"/>')
        cls = "pk" if "PK" in tag else ("uq" if tag == "UQ" else ("fk" if tag else ""))
        out.append(f'<text x="{x + 7}" y="{ry}" class="tag {cls}">{tag}</text>')
        weight = ' font-weight="700"' if "PK" in tag else ""
        out.append(f'<text x="{x + 42}" y="{ry}" class="cn"{weight}>{col}</text>')
        out.append(f'<text x="{x + BOXW - 7}" y="{ry}" class="ty" text-anchor="end">{typ}</text>')
    return out


def end_mark(p, q, kind):
    """Symbol at point p for a line that continues towards q."""
    (px, py), (qx, qy) = p, q
    dx, dy = qx - px, qy - py
    n = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / n, dy / n  # along the line, away from the box
    vx, vy = -uy, ux  # across
    at = lambda d, s=0: (px + ux * d + vx * s, py + uy * d + vy * s)
    out = []

    def bar(d):
        a, b = at(d, -6), at(d, 6)
        out.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" class="m"/>')

    def circle(d):
        c = at(d)
        out.append(f'<circle cx="{c[0]:.1f}" cy="{c[1]:.1f}" r="4" class="mc"/>')

    if kind == "one":
        bar(5); bar(10)
    elif kind == "zero_one":
        bar(5); circle(14)
    elif kind == "zero_many":
        tip = at(10)
        for s in (-6, 0, 6):
            a = at(0, s)
            out.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{tip[0]:.1f}" y2="{tip[1]:.1f}" class="m"/>')
        circle(15)
    return out


def main():
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
        "<style>.tn{font-size:12px;font-weight:800;fill:#fff}.ext{font-size:8.5px;fill:#dfe6e2}"
        ".cn{font-size:10.5px;fill:#14221c}.ty{font-size:9.5px;fill:#5b6b63}.tag{font-size:8px;font-weight:800;fill:#8a9891}"
        ".pk{fill:#b07a10}.uq{fill:#5b6b63}.fk{fill:#17734f}.r{fill:none;stroke:#17734f;stroke-width:1.4}"
        ".m{stroke:#17734f;stroke-width:1.4}.mc{fill:#fff;stroke:#17734f;stroke-width:1.4}"
        ".lb{font-size:9.5px;font-style:italic;fill:#17734f;paint-order:stroke;stroke:#fff;stroke-width:3px}</style>",
    ]
    for pts, a, b, label, pos in RELS:
        parts.append('<polyline class="r" points="' + " ".join(f"{x},{y}" for x, y in pts) + '"/>')
        parts += end_mark(pts[0], pts[1], a)
        parts += end_mark(pts[-1], pts[-2], b)
        if label:
            rot = f' transform="rotate({pos[2]} {pos[0]} {pos[1]})"' if len(pos) > 2 else ""
            parts.append(f'<text x="{pos[0]}" y="{pos[1]}" class="lb"{rot}>{label}</text>')
    for name, (x, y, ext, cols) in TABLES.items():
        parts += box(name, x, y, ext, cols)
    parts.append("</svg>")
    Path(__file__).with_name("erd.svg").write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    main()
