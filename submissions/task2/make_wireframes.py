"""Low-fidelity wireframes for S1-S11 (grey boxes, no real data).

Added on 1 Dec 2026 after the Task 2 feedback, to show the design-level view of
each screen. Writes wireframes/s1.svg ... s11.svg next to this file.
"""

from pathlib import Path

OUT = Path(__file__).with_name("wireframes")
W, H = 400, 260
INK, MID, LIGHT, FILL = "#4a4f4c", "#9aa19d", "#d9ddda", "#f3f4f3"
STAFF_TABS = ["Overview", "Gate", "Reviews", "Activity", "Visitor passes", "Permits", "Staff"]


class Svg:
    def __init__(self, w=W, h=H):
        self.w, self.h, self.p = w, h, []

    def add(self, s):
        self.p.append(s)

    def rect(self, x, y, w, h, fill="#fff", stroke=MID, r=4, dash=False, sw=1):
        d = ' stroke-dasharray="3 2"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, size=7, weight=400, color=INK, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{s}</text>')

    def bar(self, x, y, w, h=4):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{LIGHT}"/>')

    def lines(self, x, y, widths, gap=8):
        for i, w in enumerate(widths):
            self.bar(x, y + i * gap, w)

    def image(self, x, y, w, h, label="photo"):
        self.rect(x, y, w, h, fill=FILL, stroke=MID, r=3)
        self.add(f'<path d="M{x} {y}L{x + w} {y + h}M{x + w} {y}L{x} {y + h}" stroke="{LIGHT}" stroke-width="1"/>')
        self.text(x + w / 2, y + h / 2 + 2.5, label, 6.5, 600, MID, "middle")

    def button(self, x, y, w, label, primary=False, h=14):
        self.rect(x, y, w, h, fill=INK if primary else "#fff", stroke=INK, r=4)
        self.text(x + w / 2, y + h / 2 + 2.4, label, 6.5, 700, "#fff" if primary else INK, "middle")

    def field(self, x, y, w, label, hint="", h=13):
        self.text(x, y, label, 6, 700)
        self.rect(x, y + 3, w, h, r=3)
        if hint:
            self.text(x + 4, y + 12, hint, 6, 400, MID)

    def tag(self, x, y, label, w=None):
        w = w or 6 + len(label) * 4.2
        self.rect(x, y, w, 9, fill=FILL, stroke=MID, r=4.5)
        self.text(x + w / 2, y + 6.4, label, 5.5, 700, INK, "middle")

    def plate(self, x, y, w=34):
        self.rect(x, y, w, 10, fill="#fff", stroke=INK, r=2)
        self.text(x + w / 2, y + 7.2, "ABC 123", 6, 800, INK, "middle")

    def progress(self, x, y, w, frac):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="4" rx="2" fill="{LIGHT}"/>')
        self.add(f'<rect x="{x}" y="{y}" width="{w * frac}" height="4" rx="2" fill="{MID}"/>')

    def table(self, x, y, w, cols, rows, row_h=15, cell=None):
        """cols: list of (title, width share). cell(svg, col_index, cx, cy, cw) draws a cell."""
        self.rect(x, y, w, 12 + rows * row_h, r=4)
        total = sum(c[1] for c in cols)
        cx = x + 5
        xs = []
        for title, share in cols:
            xs.append((cx, w * share / total - 6))
            self.text(cx, y + 8, title.upper(), 5, 800, MID)
            cx += w * share / total
        for r in range(rows):
            ry = y + 12 + r * row_h
            self.add(f'<line x1="{x}" y1="{ry}" x2="{x + w}" y2="{ry}" stroke="{LIGHT}"/>')
            for i, (cx, cw) in enumerate(xs):
                if cell:
                    cell(self, i, cx, ry + row_h / 2, cw)
                else:
                    self.bar(cx, ry + row_h / 2 - 2, cw * 0.8)

    def svg(self):
        body = "\n".join(self.p)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'font-family="Segoe UI, Arial, sans-serif">\n{body}\n</svg>')


def browser(s, address):
    s.rect(0.5, 0.5, s.w - 1, s.h - 1, fill="#fff", stroke=INK, r=6, sw=1.2)
    s.add(f'<path d="M0.5 14H{s.w - 0.5}" stroke="{MID}"/>')
    for i in range(3):
        s.add(f'<circle cx="{9 + i * 7}" cy="7.5" r="2" fill="{LIGHT}"/>')
    s.rect(40, 3.5, 160, 8, fill=FILL, stroke=LIGHT, r=4)
    s.text(45, 9.6, address, 5.5, 400, MID)


def topbar(s, active, tabs=STAFF_TABS):
    s.rect(10, 20, 9, 9, fill=FILL, stroke=INK, r=2)
    s.text(14.5, 27, "P", 6.5, 800, INK, "middle")
    s.text(23, 27, "Campus Parking", 6.5, 800)
    x = 88
    for t in tabs:
        w = 8 + len(t) * 3.6
        if t == active:
            s.rect(x - 3, 19, w, 11, fill=FILL, stroke=INK, r=5)
        s.text(x + w / 2 - 3, 26.8, t, 5.8, 700 if t == active else 400, INK, "middle")
        x += w + 3
    s.text(390, 26.8, "Sign out", 5.8, 700, INK, "end")
    s.add(f'<path d="M0.5 35H{s.w - 0.5}" stroke="{LIGHT}"/>')


def heading(s, x, y, eyebrow, title):
    s.text(x, y, eyebrow.upper(), 5, 800, MID)
    s.text(x, y + 13, title, 12, 800)


# ---------------------------------------------------------------- screens

def s1():
    s = Svg()
    browser(s, "campus-parking / sign in")
    s.rect(10, 40, 9, 9, fill=FILL, stroke=INK, r=2)
    heading(s, 30, 62, "Smart campus parking", "Welcome back")
    s.lines(30, 82, [120, 90])
    s.field(30, 106, 150, "Email", "you@campus.edu")
    s.field(30, 132, 150, "Password", "••••••••")
    s.button(30, 158, 150, "Sign in", True)
    s.text(30, 184, "Accounts are created by an administrator.", 5.5, 400, MID)
    s.text(30, 196, "Driver view: where to park now →", 6, 700)
    s.image(210, 20, 182, 232, "illustration / tagline")
    return s


def s2():
    s = Svg()
    browser(s, "#/overview")
    topbar(s, "Overview")
    heading(s, 12, 48, "Parking overview", "Good day, Name.")
    s.button(340, 52, 50, "Refresh")
    for i, label in enumerate(["Spaces available", "Parking lots", "Recommendation"]):
        x = 12 + i * 127
        s.rect(x, 74, 120, 48, fill=FILL if i == 0 else "#fff", stroke=MID)
        s.text(x + 8, 86, label, 6, 700)
        s.text(x + 8, 106, "##" if i < 2 else "Lot ?", 13, 800)
        s.bar(x + 8, 112, 50)
    s.text(12, 138, "Campus lots", 8, 800)
    for i in range(2):
        x = 12 + i * 192
        s.rect(x, 146, 186, 76)
        s.rect(x + 8, 154, 14, 14, fill=FILL, stroke=MID, r=3)
        s.tag(x + 150, 156, "Open")
        s.text(x + 8, 182, f"Lot {'AB'[i]}", 8, 800)
        s.text(x + 8, 200, "## spaces available", 7, 700)
        s.text(x + 178, 200, "of 50", 6, 400, MID, "end")
        s.progress(x + 8, 206, 170, 0.45 if i == 0 else 0.8)
    return s


def s3():
    s = Svg(150, 260)
    s.rect(0.5, 0.5, 149, 259, fill="#fff", stroke=INK, r=14, sw=1.2)
    s.rect(55, 6, 40, 5, fill=LIGHT, stroke=LIGHT, r=2.5)
    s.rect(12, 18, 9, 9, fill=FILL, stroke=INK, r=2)
    s.text(25, 25, "Campus Parking", 6, 800)
    s.text(138, 25, "time", 5.5, 400, MID, "end")
    heading(s, 12, 42, "Where to park now", "Go to Lot ?")
    s.bar(12, 62, 80)
    s.rect(12, 72, 126, 46, fill=FILL, stroke=INK, r=8)
    s.text(20, 84, "RECOMMENDED", 5, 800, MID)
    s.text(20, 100, "Lot ?", 13, 800)
    s.text(20, 111, "## of 50 spaces free", 6)
    s.rect(12, 126, 126, 56, r=6)
    for i in range(2):
        y = 138 + i * 22
        s.text(20, y, f"Lot {'AB'[i]}", 6.5, 700)
        s.text(130, y, "## free", 6.5, 700, INK, "end")
        s.progress(20, y + 5, 110, 0.5 if i == 0 else 0.85)
    s.button(12, 190, 126, "Refresh", h=16)
    s.text(75, 218, "Updated just now", 5.5, 400, MID, "middle")
    s.text(75, 234, "Staff sign in", 6, 700, INK, "middle")
    return s


def s4():
    s = Svg()
    browser(s, "#/gate")
    topbar(s, "Gate")
    heading(s, 12, 48, "Gate camera", "Gate checks")
    s.rect(12, 70, 220, 182)
    s.text(20, 82, "ESP32-CAM", 7, 800)
    s.tag(186, 75, "Status")
    s.image(20, 90, 204, 112, "live camera feed")
    s.rect(180, 168, 38, 28, fill="#fff", stroke=MID, r=3)
    s.text(199, 185, "last photo", 5, 400, MID, "middle")
    s.button(20, 210, 80, "Capture and check", True)
    s.button(106, 210, 68, "Camera settings")
    s.text(20, 240, "result card appears here (S5)", 6, 400, MID)
    s.rect(240, 70, 150, 90)
    s.text(248, 82, "Live lot model", 7, 800)
    s.rect(312, 74, 70, 10, r=3)
    s.text(316, 81.5, "Lot ▾", 5.5)
    s.image(248, 90, 134, 52, "lot occupancy model")
    s.text(248, 152, "## / 50 open", 6, 700)
    s.rect(240, 166, 150, 86)
    s.text(248, 178, "Photo check timeline", 7, 800)
    for i in range(5):
        y = 190 + i * 12
        s.add(f'<circle cx="252" cy="{y - 2}" r="3" fill="#fff" stroke="{MID}"/>')
        s.bar(260, y - 4, 90 - i * 6)
        s.text(382, y, "time", 5, 400, MID, "end")
    return s


def s5():
    s = Svg()
    browser(s, "#/gate  (after Capture and check)")
    topbar(s, "Gate")
    heading(s, 12, 48, "Gate camera", "Gate checks")
    s.rect(12, 70, 220, 182)
    s.image(20, 78, 204, 70, "camera feed")
    s.button(20, 154, 80, "Capture and check", True)
    s.text(20, 182, "✔ Decision: [ALLOW] · barrier opening", 6.5, 700)
    s.rect(20, 190, 204, 40, fill=FILL, stroke=INK, r=4)
    s.add(f'<rect x="20" y="190" width="4" height="40" fill="{INK}"/>')
    s.tag(30, 198, "DECISION")
    s.plate(80, 197)
    s.text(122, 204, "Reason in plain words", 6.5, 700)
    s.bar(122, 212, 80)
    s.text(20, 244, "ALLOW · DENY · REVIEW · INSPECT", 5.5, 700, MID)
    s.rect(240, 70, 150, 182)
    s.text(248, 82, "Photo check timeline", 7, 800)
    steps = ["Photo requested", "Photo captured", "Sent for check", "Plate read · ##%", "Decision + reason", "Event recorded"]
    for i, t in enumerate(steps):
        y = 100 + i * 22
        s.add(f'<circle cx="252" cy="{y - 2}" r="3.5" fill="#fff" stroke="{INK}"/>')
        if i < len(steps) - 1:
            s.add(f'<path d="M252 {y + 2}V{y + 17}" stroke="{LIGHT}"/>')
        s.text(260, y, t, 6, 700)
        s.text(382, y, "time", 5, 400, MID, "end")
    return s


def s6():
    s = Svg()
    browser(s, "#/reviews")
    topbar(s, "Reviews")
    heading(s, 12, 48, "Security", "Reviews waiting")
    s.rect(110, 52, 12, 10, fill=FILL, stroke=MID, r=5)
    s.text(116, 59.5, "n", 6, 800, INK, "middle")
    s.button(250, 52, 64, "Delete selected")
    s.button(320, 52, 70, "Refresh")

    def cell(sv, i, cx, cy, cw):
        if i == 0:
            sv.rect(cx, cy - 4, 8, 8, r=1.5)
        elif i == 2:
            sv.image(cx, cy - 7, 30, 14, "")
        elif i == 3:
            sv.plate(cx, cy - 5)
        elif i == 4:
            sv.text(cx, cy + 2, "##%", 6.5, 800)
        elif i == 6:
            sv.tag(cx, cy - 4.5, "REVIEW")
        elif i == 7:
            sv.button(cx, cy - 6, 24, "Open", h=12)
            sv.button(cx + 27, cy - 6, 26, "Delete", h=12)
        else:
            sv.bar(cx, cy - 2, cw * 0.8)

    s.table(12, 74, 378, [("", .4), ("Time", 1.1), ("Photo", 1), ("Plate read", 1.1), ("Conf.", .8),
                          ("Reason", 2.3), ("Type", .9), ("", 1.5)], 6, row_h=26, cell=cell)
    s.text(12, 252, "Oldest first · photo shown only to security and admin", 5.5, 400, MID)
    return s


def s7():
    s = Svg()
    browser(s, "#/reviews/:id")
    topbar(s, "Reviews")
    s.text(12, 48, "← Back to reviews", 6, 700)
    s.rect(12, 56, 190, 196)
    s.image(20, 64, 174, 130, "gate photo")
    s.text(20, 206, "Captured time · camera · lot", 5.5, 400, MID)
    s.button(20, 214, 76, "Delete this check")
    s.rect(210, 56, 180, 196)
    s.text(218, 72, "Review gate check", 9, 800)
    s.tag(330, 65, "REVIEW")
    s.bar(218, 80, 90)
    s.field(218, 96, 164, "Plate read (edit if needed)", "ABC 123")
    s.text(218, 126, "Read confidence", 6)
    s.text(382, 126, "##%", 7, 800, INK, "end")
    s.rect(218, 132, 164, 16, fill=FILL, stroke=LIGHT, r=3)
    s.text(224, 142.5, "Possible match: plate · permit · valid until", 5.8, 700)
    s.text(218, 160, "Note", 6, 700)
    s.rect(218, 164, 164, 34, r=3)
    s.text(222, 174, "Why you decided…", 5.8, 400, MID)
    s.button(218, 208, 80, "Allow", True, h=18)
    s.button(302, 208, 80, "Deny", h=18)
    s.text(218, 240, "Already decided → read-only", 5.5, 400, MID)
    return s


def s8():
    s = Svg()
    browser(s, "#/activity")
    topbar(s, "Activity")
    heading(s, 12, 48, "Gate activity", "Recent gate decisions")
    x = 150
    for i, c in enumerate(["All", "Allow", "Deny", "Review", "Inspect"]):
        w = 12 + len(c) * 4
        s.rect(x, 54, w, 12, fill=FILL if i == 0 else "#fff", stroke=INK if i == 0 else MID, r=6)
        s.text(x + w / 2, 62, c, 5.8, 700, INK, "middle")
        x += w + 4
    s.rect(340, 54, 50, 12, r=3)
    s.text(344, 62, "Period ▾", 5.8)

    def cell(sv, i, cx, cy, cw):
        if i == 1:
            sv.tag(cx, cy - 4.5, "DECISION")
        elif i == 2:
            sv.plate(cx, cy - 5)
        elif i == 3:
            sv.bar(cx, cy - 2, cw * 0.9)
        else:
            sv.bar(cx, cy - 2, cw * 0.6)

    s.table(12, 76, 378, [("Time", 1), ("Decision", 1), ("Plate", 1), ("Reason", 3), ("Lot", .7)], 8, row_h=18, cell=cell)
    s.text(201, 250, "## decisions · refreshes every few seconds", 5.5, 400, MID, "middle")
    return s


def s9():
    s = Svg()
    browser(s, "#/passes")
    topbar(s, "Visitor passes")
    heading(s, 12, 48, "Visitors", "Visitor passes")
    s.rect(270, 54, 30, 12, fill=FILL, stroke=INK, r=6)
    s.text(285, 62, "Active", 5.8, 700, INK, "middle")
    s.rect(304, 54, 22, 12, r=6)
    s.text(315, 62, "All", 5.8, 700, INK, "middle")
    s.button(332, 53, 58, "New pass", True)
    s.rect(12, 74, 378, 78, dash=True, stroke=INK)
    s.text(20, 88, "New visitor pass  (form, S9·F)", 8, 800)
    s.bar(20, 94, 200)
    s.field(20, 108, 112, "Plate number *", "ABC 123")
    s.field(140, 108, 112, "Starts *", "date / time")
    s.field(260, 108, 122, "Ends *", "start + 4 h")
    s.text(20, 136, "⚠ error under the field", 5.8, 700, INK)
    s.button(276, 132, 46, "Cancel")
    s.button(328, 132, 54, "Save pass", True)

    def cell(sv, i, cx, cy, cw):
        if i == 0:
            sv.tag(cx, cy - 4.5, "ACTIVE")
        elif i == 1:
            sv.plate(cx, cy - 5)
        else:
            sv.bar(cx, cy - 2, cw * 0.7)

    s.table(12, 160, 378, [("Status", 1), ("Plate", 1), ("Starts", 1.3), ("Ends", 1.3), ("Host", 1)], 4, row_h=20, cell=cell)
    return s


def s10():
    s = Svg()
    browser(s, "#/permits")
    topbar(s, "Permits")
    heading(s, 12, 48, "Administration", "Parking permits")
    s.rect(300, 54, 90, 13, r=4)
    s.text(306, 62.5, "Search plate…", 5.8, 400, MID)
    s.rect(12, 74, 378, 46, dash=True, stroke=INK)
    s.text(20, 88, "Add vehicle  (form, S10·F)", 8, 800)
    s.field(20, 96, 150, "Plate number", "ABC 123")
    s.button(178, 99, 60, "Add vehicle", True)
    s.rect(12, 126, 378, 126)
    s.plate(20, 134)
    s.bar(60, 137, 100)
    s.button(330, 132, 52, "Add permit")

    def cell(sv, i, cx, cy, cw):
        if i == 1:
            sv.tag(cx, cy - 4.5, "STATUS")
        elif i == 4:
            sv.button(cx, cy - 6, 36, "Suspend", h=12)
            sv.button(cx + 40, cy - 6, 50, "Cancel permit", h=12)
        else:
            sv.bar(cx, cy - 2, cw * 0.7)

    s.table(20, 150, 362, [("Type", 1), ("Status", 1), ("Valid from", 1.1), ("Valid until", 1.1), ("", 1.8)], 2, row_h=18, cell=cell)
    s.rect(20, 204, 362, 40, dash=True, stroke=MID)
    s.text(26, 214, "Add permit form: type ▾ · valid from · valid until · Save", 6, 700, INK)
    s.text(26, 228, "Cancel permit asks a second question first", 5.5, 400, MID)
    return s


def s11():
    s = Svg()
    browser(s, "#/staff")
    topbar(s, "Staff")
    heading(s, 12, 48, "Administration", "Staff accounts")
    s.button(336, 53, 54, "Add staff", True)
    s.rect(12, 74, 378, 48, dash=True, stroke=INK)
    s.text(20, 87, "Add staff  (form, S11·F)", 8, 800)
    s.field(20, 94, 130, "User ID", "from the Users list")
    s.field(158, 94, 110, "Name")
    s.field(276, 94, 60, "Role ▾")
    s.button(342, 97, 40, "Add", True)

    def cell(sv, i, cx, cy, cw):
        if i == 2:
            sv.rect(cx, cy - 6, 46, 12, r=3)
            sv.text(cx + 4, cy + 2, "Role ▾", 5.8)
        elif i == 3:
            sv.tag(cx, cy - 4.5, "ACTIVE")
        elif i == 4:
            sv.button(cx, cy - 6, 50, "Set inactive", h=12)
        else:
            sv.bar(cx, cy - 2, cw * 0.7)

    s.table(12, 130, 378, [("Name", 1.3), ("User ID", 1), ("Role", 1), ("Access", .9), ("", 1.1)], 5, row_h=20, cell=cell)
    s.text(12, 252, "Own row: role and access locked (cannot remove your own access)", 5.5, 400, MID)
    return s


SCREENS = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11]

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for i, make in enumerate(SCREENS, 1):
        (OUT / f"s{i}.svg").write_text(make().svg(), encoding="utf-8")
    print(f"wrote {len(SCREENS)} wireframes to {OUT}")
