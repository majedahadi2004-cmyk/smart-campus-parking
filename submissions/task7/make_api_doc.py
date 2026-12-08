"""Builds api.html (the Task 7 API document) from demo_results.json.

The sample responses are the real answers recorded by python/tools/api_demo.py
against the running service and the live database on 8 December 2026.
    python make_api_doc.py
"""

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = json.loads((HERE / "demo_results.json").read_text(encoding="utf-8"))
RESULTS = {r["step"]: r for r in RUN["results"]}
REASON = {200: "OK", 201: "Created", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 409: "Conflict"}
TOKEN = {"admin": "&lt;admin access token&gt;", "security": "&lt;security access token&gt;", "staff": "&lt;staff access token&gt;"}


def esc(text):
    return html.escape(text, quote=False)


def sample(step, note=""):
    r = RESULTS[step]
    method, path = r["request"].split(" ", 1)
    lines = [f'<span class="m">{method}</span> {esc(path)}']
    if r["who"] in TOKEN:
        lines.append(f'<span class="c">Authorization: Bearer {TOKEN[r["who"]]}</span>')
    if r["body"] is not None:
        lines.append('<span class="c">Content-Type: application/json</span>')
        lines.append("")
        lines.append(esc(json.dumps(r["body"], indent=2)))
    response = r["response"]
    if isinstance(response, list):
        response = response[:1]
    status = r["got"]
    cls = "ok" if status < 400 else "bad"
    out = esc(json.dumps(response, indent=2))
    title = f'<div class="ex-h"><b>{esc(step)}</b> · {esc(r["who"])}{(" · " + note) if note else ""}</div>'
    return (
        f'<div class="ex">{title}<pre class="req">' + "\n".join(lines) + "</pre>"
        f'<pre class="res"><span class="{cls}">→ {status} {REASON.get(status, "")}</span>\n{out}</pre></div>'
    )


ENDPOINTS = [
    ("GET", "/health", "anyone", "200", "", "Service and database status"),
    ("GET", "/api/me", "any staff", "200", "401, 403", "Who is signed in and their role"),
    ("GET", "/api/passes?active=true", "admin, security, staff", "200", "401, 403", "UC-08 list visitor passes"),
    ("POST", "/api/passes", "admin, security, staff", "201", "400, 401, 403, 409", "UC-08 issue a pass (host = caller)"),
    ("GET", "/api/passes/current?plate=", "admin, security, staff", "200", "400, 401, 403", "UC-08 5b current pass for a plate"),
    ("PATCH", "/api/passes/{id}", "admin, security, staff", "200", "400, 401, 403, 404", "UC-08 5b extend a pass"),
    ("GET", "/api/vehicles?plate=", "admin", "200", "401, 403", "UC-04 find vehicles and permits"),
    ("POST", "/api/vehicles", "admin", "201", "400, 401, 403, 409", "UC-04 register a vehicle"),
    ("POST", "/api/vehicles/{id}/permits", "admin", "201", "400, 401, 403, 404", "UC-04 add a permit"),
    ("PATCH", "/api/permits/{id}", "admin", "200", "400, 401, 403, 404, 409", "UC-04 suspend, reactivate, cancel"),
    ("GET", "/api/reviews?status=open", "admin, security", "200", "400, 401, 403", "UC-06 review queue"),
    ("GET", "/api/reviews/{id}", "admin, security", "200", "400, 401, 403, 404", "UC-06 one review"),
    ("POST", "/api/reviews/{id}/decision", "admin, security", "200", "400, 401, 403, 404, 409", "UC-06 allow / deny, correct plate"),
    ("GET", "/api/staff", "admin", "200", "401, 403", "UC-10 staff accounts"),
    ("POST", "/api/staff", "admin", "201", "400, 401, 403, 409", "UC-10 add a staff profile"),
    ("PATCH", "/api/staff/{user_id}", "admin", "200", "400, 401, 403, 404", "UC-10 change role or access"),
    ("POST", "/check-plate", "admin", "200", "400, 401, 403, 502", "Gate check, typed plate (Task 6)"),
    ("POST", "/check-permission", "admin", "200", "400, 401, 403, 413, 503", "Gate check, camera photo (Task 6)"),
]


def endpoint_rows():
    rows = []
    for method, path, roles, ok, errs, use in ENDPOINTS:
        rows.append(f'<tr><td><span class="verb {method.lower()}">{method}</span></td><td><code>{esc(path)}</code></td>'
                    f"<td>{roles}</td><td>{ok}</td><td>{errs}</td><td>{use}</td></tr>")
    return "\n".join(rows)


def results_rows():
    rows = []
    for i, r in enumerate(RUN["results"], 1):
        mark = '<span class="ok">✔</span>' if r["ok"] else '<span class="bad">✘</span>'
        method, path = r["request"].split(" ", 1)
        short = path if len(path) < 44 else path[:41] + "…"
        rows.append(f"<tr><td>{i}</td><td>{esc(r['step'])}</td><td>{r['who']}</td><td><code>{method} {esc(short)}</code></td>"
                    f"<td>{r['expected']}</td><td>{r['got']}</td><td>{mark}</td></tr>")
    return "\n".join(rows)


passed = sum(r["ok"] for r in RUN["results"])
total = len(RUN["results"])

page = (HERE / "api_template.html").read_text(encoding="utf-8")
page = page.replace("{{ENDPOINTS}}", endpoint_rows()).replace("{{RESULTS}}", results_rows())
page = page.replace("{{PASSED}}", str(passed)).replace("{{TOTAL}}", str(total))
for key, step, note in [
    ("S_CREATE", "Create visitor pass", "valid data is saved"),
    ("S_READ", "Read it back (saved)", "first row shown"),
    ("S_EMPTY", "Empty plate", "rejected, nothing saved"),
    ("S_ORDER", "Ends before it starts", ""),
    ("S_NOAUTH", "No sign-in", ""),
    ("S_ROLE", "Staff adds a vehicle", "wrong role"),
    ("S_DUP", "Second pass for same plate", "business rule"),
    ("S_EXTEND", "Extend the pass", ""),
    ("S_PERMIT", "Admin adds a permit", ""),
    ("S_TYPE", "Unknown permit type", ""),
    ("S_CANCEL", "Reactivate cancelled permit", "business rule"),
    ("S_REVIEW", "Review that does not exist", ""),
    ("S_SELF", "Admin removes own access", "role-controlled action"),
]:
    page = page.replace("{{" + key + "}}", sample(step, note))
(HERE / "api.html").write_text(page, encoding="utf-8")
print(f"api.html written ({passed}/{total} live checks)")
