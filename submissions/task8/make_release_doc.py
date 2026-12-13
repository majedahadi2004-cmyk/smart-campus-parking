"""Builds release.html (the Task 8 document) from the recorded test results.

Inputs (all recorded on 13 December 2026, release v1.0.0):
  unit_results.xml       pytest --junitxml (python/)
  api_demo_results.json  python/tools/api_demo.py against the running service and live database
  e2e_results.json       python/tools/e2e_check.py against the running service and live database
    python make_release_doc.py
"""

import html
import json
import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
E2E = json.loads((HERE / "e2e_results.json").read_text(encoding="utf-8"))
API = json.loads((HERE / "api_demo_results.json").read_text(encoding="utf-8"))
UNIT = OrderedDict()
for case in ET.parse(HERE / "unit_results.xml").getroot().iter("testcase"):
    suite = case.get("classname").split(".")[-1]
    ok = not any(child.tag in ("failure", "error") for child in case)
    UNIT.setdefault(suite, []).append((case.get("name"), ok))


def esc(text):
    return html.escape(str(text), quote=False)


def mark(ok):
    return '<span class="ok">PASS</span>' if ok else '<span class="bad">FAIL</span>'


unit_total = sum(len(v) for v in UNIT.values())
unit_pass = sum(ok for v in UNIT.values() for _, ok in v)
api_total, api_pass = len(API["results"]), sum(r["ok"] for r in API["results"])
e2e_total, e2e_pass = len(E2E["results"]), sum(r["ok"] for r in E2E["results"])

# steps, requirement and defect for each live test case
E2E_INFO = {
    "TC-INT-01": ("GET /health on the running service.", "NFR (setup)", ""),
    "TC-E2E-01": ("Without signing in, call the public lot_availability function (what the driver page uses).", "FR-15", ""),
    "TC-E2E-02": ("Admin sends the clean synthetic photo TST-1274__clean.jpg to POST /check-permission for Lot A; time the answer.", "FR-10, FR-11, NFR-01", "DEF-03, DEF-04"),
    "TC-E2E-02b": ("Admin sends the typed plate \"tst 1274\" at 95% confidence to POST /check-plate for Lot A.", "FR-11, FR-05", "DEF-04"),
    "TC-E2E-03": ("Admin sends TST-2507__clean.jpg (permit cancelled) to POST /check-permission.", "FR-10, FR-11", "DEF-04"),
    "TC-E2E-04": ("Admin sends TST-2233__heavy-blur.jpg to POST /check-permission.", "FR-10, FR-11", "DEF-04"),
    "TC-SEC-01": ("Wait 4 s, then read the new gate event as admin.", "FR-18", ""),
    "TC-SEC-02": ("Try the photo's public link and an anonymous download from the gate-photos bucket.", "FR-18", ""),
    "TC-E2E-05": ("Sign in as security; GET /api/reviews?status=open; find the case; check the order.", "FR-12", "DEF-02 (fixed)"),
    "TC-E2E-06": ("Security posts allow with corrected plate TST-2233 and a 1,535-character note.", "FR-13", "DEF-01 (fixed)"),
    "TC-E2E-07": ("Security posts a second decision (deny) for the same case.", "FR-13", ""),
    "TC-E2E-08": ("Admin reads the gate events made in this run.", "FR-14", ""),
    "TC-SEC-03": ("Staff reads the same gate events straight from the database with their own token.", "FR-02, FR-14", ""),
    "TC-SEC-04": ("Anonymous REST read of vehicles.", "FR-02", ""),
    "TC-SEC-05": ("Anonymous REST read of profiles.", "FR-02, FR-04", ""),
    "TC-VAL-01": ("Admin uploads a text file as the photo.", "FR-10", ""),
    "TC-VAL-02": ("Admin sends lot_id = \"not-a-lot\".", "FR-10", ""),
    "TC-RBAC-01": ("Staff calls POST /check-plate.", "FR-02", ""),
    "TC-RBAC-02": ("Security calls POST /check-plate.", "FR-02", ""),
    "TC-RBAC-03": ("Call POST /check-plate with no token.", "FR-01", ""),
    "TC-E2E-09": ("Admin calls delete_gate_events with the IDs made in this run, then reads them again.", "FR-17", ""),
}


def e2e_rows():
    out = []
    for r in E2E["results"]:
        steps, fr, defect = E2E_INFO.get(r["tc"], ("", "", ""))
        actual = esc(r["actual"])
        if len(actual) > 230:
            actual = actual[:230] + "…"
        out.append(f'<tr><td><b>{esc(r["tc"])}</b><br>{esc(r["title"])}</td><td>{esc(steps)}</td><td>{esc(r["expected"])}</td>'
                   f'<td>{actual}</td><td>{mark(r["ok"])}</td><td>{esc(fr)}</td><td>{esc(defect) or "–"}</td></tr>')
    return "\n".join(out)


def api_rows():
    out = []
    for i, r in enumerate(API["results"], 1):
        out.append(f'<tr><td>API-{i:02d}</td><td>{esc(r["step"])}</td><td>{esc(r["who"])}</td><td><code>{esc(r["request"])}</code></td>'
                   f'<td>{r["expected"]}</td><td>{r["got"]}</td><td>{mark(r["ok"])}</td></tr>')
    return "\n".join(out)


SUITE_INFO = {
    "test_rules": ("Unit", "Gate decision rules in order, plate matching, spot checks (FR-11)"),
    "test_plate_reader": ("Unit", "Photo decoding, shrinking, reading synthetic plates (FR-10)"),
    "test_retention": ("Unit", "When review photos are deleted (NFR-02)"),
    "test_api": ("Integration (fake DB)", "Gate check routes: sign-in, admin role, lot validation, CORS (FR-01, FR-02, FR-10)"),
    "test_rest_api": ("Integration (fake DB)", "Staff /api routes: 201/400/401/403/404/409, error shape, log privacy (FR-04 to FR-09, FR-12, FR-13)"),
}


def unit_summary():
    rows = []
    for suite, cases in UNIT.items():
        level, what = SUITE_INFO.get(suite, ("", ""))
        passed = sum(ok for _, ok in cases)
        rows.append(f"<tr><td><code>{suite}.py</code></td><td>{level}</td><td>{esc(what)}</td><td>{passed} / {len(cases)}</td></tr>")
    return "\n".join(rows)


def unit_list():
    parts = []
    for suite, cases in UNIT.items():
        items = ", ".join(f'{esc(n)}{"" if ok else " (FAIL)"}' for n, ok in cases)
        parts.append(f"<p class='small'><b>{suite}.py</b> ({len(cases)}): {items}</p>")
    return "\n".join(parts)


page = (HERE / "release_template.html").read_text(encoding="utf-8")
for key, value in {
    "{{UNIT_PASS}}": unit_pass, "{{UNIT_TOTAL}}": unit_total,
    "{{API_PASS}}": api_pass, "{{API_TOTAL}}": api_total,
    "{{E2E_PASS}}": e2e_pass, "{{E2E_TOTAL}}": e2e_total,
    "{{ALL_PASS}}": unit_pass + api_pass + e2e_pass, "{{ALL_TOTAL}}": unit_total + api_total + e2e_total,
    "{{E2E_ROWS}}": e2e_rows(), "{{API_ROWS}}": api_rows(),
    "{{UNIT_SUMMARY}}": unit_summary(), "{{UNIT_LIST}}": unit_list(),
    "{{RUN_DATE}}": E2E["run_at"][:16].replace("T", " ") + " UTC",
}.items():
    page = page.replace(key, str(value))
assert "{{" not in page, "a placeholder was left in the template"
(HERE / "release.html").write_text(page, encoding="utf-8")
print(f"release.html: unit {unit_pass}/{unit_total}, API {api_pass}/{api_total}, end-to-end {e2e_pass}/{e2e_total}")
