"""Builds final_report.html and final_report.pdf from main_template.html,
../report/draft_report.html (evaluation, impact, limitations), guide.html and
appendices.html. Run with system Python (needs pypdfium2 for the page numbers)."""
import re, subprocess, sys
from pathlib import Path
import pypdfium2 as pdfium

HERE = Path(__file__).resolve().parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
read = lambda p: (HERE / p).read_text(encoding="utf-8").replace("\r\n", "\n")

def must(s, pairs):
    for a, b in pairs:
        if a not in s: sys.exit(f"text not found: {a[:80]}")
        s = s.replace(a, b)
    return s

def between(s, a, b):
    i = s.index(a); i = s.index("\n", i) + 1
    return s[i:s.index(b, i)]

draft, guide, app = read("../report/draft_report.html"), read("guide.html"), read("appendices.html")
sec = lambda n, m: between(draft, f'<span class="n">{n}</span>', f'<span class="n">{m}</span>').rsplit("<h2", 1)[0]
s1, ev, im, li = sec("01", "02"), sec("02", "03"), sec("03", "04"), sec("04", "05")

dfd = s1[s1.index("<svg"):s1.index("</svg>") + 6]
impl = between(s1, "<h3>1.2", "<svg")
deploy = between(s1, "<h3>1.3", "\x00") if "\x00" in s1 else s1[s1.index("\n", s1.index("<h3>1.3")) + 1:]

ev = re.sub(r"<h3>2\.(\d) ", r"<h3>13.\1 ", ev)
ev = must(ev, [
    ("Driver page, no sign-in, forecast", "Driver page, no sign-in"),
    ("TC-E2E-01, test_forecast_is_public_and_within_capacity; screenshot 18 Dec", "TC-E2E-01, UAT-01; screenshot 18 Dec"),
    ("Requirement (Task 3)", "Requirement"),
    ("Rules in order, incl. lot and hour", "Decision rules in order"),
    ("13.3 Brief requirements added after Task 3, and the brief's acceptance list", "13.3 The brief's acceptance list"),
])
new_rows = """    <tr><td>FR-19</td><td>Permit rules by lot and hour</td><td>10 lot and hour tests in test_rules.py; real plates checked without saving (18 Dec); HW-19/20 on the model not run</td><td>pass (automated)</td><td><span class="part">Partly met</span></td></tr>
    <tr><td>FR-20</td><td>Manual barrier open with reason</td><td>test_security_opens_barrier_by_hand, test_manual_open_needs_a_reason_and_the_right_role; HW-21 on the model not run</td><td>pass (automated)</td><td><span class="part">Partly met</span></td></tr>
    <tr><td>FR-21</td><td>Violation report with photo</td><td>test_security_reports_violation_in_own_name, test_violation_rules, test_violation_photo_is_shrunk_and_saved, test_old_violation_photo_is_deleted_after_the_limit; table live since 18 Dec</td><td>pass (automated); no live report yet</td><td><span class="part">Partly met</span></td></tr>
    <tr><td>FR-22</td><td>Hourly forecast per lot</td><td>test_forecast.py (9), test_forecast_is_public_and_within_capacity; EVALUATION.md</td><td>1.72 vs 2.05, synthetic data</td><td><span class="part">Partly met</span></td></tr>
"""
i = ev.index("<td>NFR-02</td>"); j = ev.index("</tr>\n", i) + 6
ev = ev[:j] + new_rows + ev[j:]
ev = re.sub(r"    <tr><td>(Manual barrier open \(security\)|Violation report with photo)</td><td>(Saved|API).*?</tr>\n", "", ev)
ev = re.sub(r'<p class="small"><b>Summary\.</b>.*?</p>', '<div class="callout"><b>Summary.</b> Of the 6 objectives, 2 are met (O3, O5), 2 are met in part or on synthetic data only (O2, O6), 1 is not met (O1) and 1 is not yet tested (O4). Of the 24 requirements, 17 are met, 5 partly met (FR-14, FR-19 to FR-22), 1 not met (NFR-01) and 1 not yet tested (FR-03). The charter asked for O1 to O5 to be met, so its acceptance criteria are <b>not fully satisfied</b>; the open actions in section 15 are what remains.</div>', ev, flags=re.S)
intro = '<p class="small"><b>Decisions.</b> <span class="met">Met</span>: target reached, evidence cited. <span class="part">Partly met</span>: reached in part, only under a stated condition, or shown by automated tests while its model or live test is still open. <span class="not">Not met</span>: measured and missed. <span class="nyt">Not yet tested</span>: built, but not measured. Test IDs: <code>test_*</code> are automated tests in <code>python/tests/</code>; TC-, API- and UAT- are release v1.0.0 cases [12]; HW- are model tests [13].</p>\n'
ev = intro + ev

im = must(im, [("(revision R10)", "(action R9)"), ("(revision R1)", "(action R1)"), ("(section 07)", "(section 17)"), ("disclosed (05.3)", "disclosed (Appendix F)")])
li = re.sub(r"<h3>4\.(\d) ", r"<h3>15.\1 ", li)
li = must(li, [("Reflection and future improvements", "Lessons and future improvements")])

refs = draft[draft.index('<ol class="refs">'):draft.index("</ol>", draft.index('<ol class="refs">'))]
refs += """  <li>D. C. Shoup, "Cruising for parking," Transport Policy, 13(6), 479–486, 2006. https://doi.org/10.1016/j.tranpol.2006.05.005</li>
  <li>T. Lin, H. Rivano and F. Le Mouël, "A survey of smart parking solutions," IEEE Trans. Intelligent Transportation Systems, 18(12), 3229–3253, 2017. https://doi.org/10.1109/TITS.2017.2685143</li>
  <li>F. Al-Turjman and A. Malekloo, "Smart parking in IoT-enabled cities: A survey," Sustainable Cities and Society, 49, 101608, 2019. https://doi.org/10.1016/j.scs.2019.101608</li>
  <li>S. Du, M. Ibrahim, M. Shehata and W. Badawy, "Automatic license plate recognition (ALPR): A state-of-the-art review," IEEE Trans. Circuits and Systems for Video Technology, 23(2), 311–325, 2013. https://doi.org/10.1109/TCSVT.2012.2203741</li>
  <li>R. Laroca et al., "A robust real-time automatic license plate recognition based on the YOLO detector," Int. Joint Conf. on Neural Networks (IJCNN), 2018. https://doi.org/10.1109/IJCNN.2018.8489629</li>
  <li>European Data Protection Board, Guidelines 3/2019 on processing of personal data through video devices, version 2.0, 2020. https://www.edpb.europa.eu</li>
  <li>T2 Systems, Permits &amp; enforcement (T2 Flex), https://www.t2systems.com/flex/ (retrieved 30 Nov 2026).</li>
  <li>Genetec, AutoVu automatic license plate recognition, https://www.genetec.com/products/unified-security/autovu (retrieved 30 Nov 2026).</li>
  <li>M. Abdelhadi, Storyboard, wireframes and navigation map (Task 2), CSCI490, 2026.</li>
  <li>M. Abdelhadi, Database design and ERD (Task 5), CSCI490, 2026.</li>
</ol>
<p class="small"><b>Third-party licences.</b> React, Vite, FastAPI and Supabase JS: MIT. OpenCV and EasyOCR: Apache 2.0. Ultralytics YOLO and the licence-plate detector: AGPL-3.0, which suits an open academic project but would need another licence or detector in a closed commercial product.</p>"""

def body(doc):  # everything after the cover page
    return doc[doc.index("</section>") + 10:doc.index("</body>")]

g = body(guide)
g = re.sub(r'<span class="n">0(\d)</span>', r'<span class="n">G\1</span>', g)
g = re.sub(r"\(see section 0(\d)\)", r"(see section G\1)", g)
g = must(g, [("in the order of section 02", "in the order of section G2")])
g = re.sub(r'<div class="callout"><strong>AI use\..*?</div>', "", g, flags=re.S)
a = body(app)
part = lambda n, t, d: f'<section class="part-page"><p>{n}</p><h1>{t}</h1><p class="d">{d}</p></section>\n'

t = read("main_template.html")
for k, v in {"DFD": dfd, "IMPL": impl, "DEPLOY": deploy, "EVAL": ev, "IMPACT": im, "LIMITS": li, "REFS": refs}.items():
    t = t.replace(f"%%{k}%%", v)
t = t.replace("(Figure 7)", "(Figure 6)")
t += part("Part II", "Installation, configuration and operating guide", "How to set up, run, use, troubleshoot, back up and recover the system. No password or secret key appears in this guide.")
t += '<div class="guide">' + g + "</div>\n"
t += part("Part III", "Appendices", "A Requirements traceability matrix · B Data dictionary · C Test summary · D Release notes · E Configuration management · F Contributions, reflection and AI use")
t += '<div class="appx">' + a + "</div>\n"

css = """
h2.page { break-before: page; margin-top: 0; } table { break-inside: auto !important; } tr { break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 8pt; background: var(--soft); padding: 0 .8mm; border-radius: 1mm; }
th code { background: none; color: inherit; }
td code { font-size: 7.3pt; overflow-wrap: anywhere; }
.tight td, .tight th { padding: 1.1mm 1.6mm; font-size: 8pt; line-height: 1.38; vertical-align: top; }
.xs td, .xs th { padding: .9mm 1.3mm; font-size: 7.6pt; line-height: 1.36; vertical-align: top; }
.appx .tight td, .appx .tight th { padding: 1mm 1.4mm; font-size: 7.7pt; }
.met,.pass { color: #17734f; font-weight: 800; } .not,.fail { color: #b3261e; font-weight: 800; } .part,.open { color: #8a6d00; font-weight: 800; } .nyt { color: #5b6b63; font-weight: 800; }
.appx .pass,.appx .open,.appx .fail { font-weight: 600; }
.req td { padding: .62mm 1.3mm; } pre { break-inside: avoid; } ol.steps li { break-inside: avoid; } h3, .keep { break-after: avoid; } table { box-decoration-break: clone; -webkit-box-decoration-break: clone; border-color: transparent !important; }
svg.dfd { width: 80%; height: auto; display: block; margin: 1mm auto; }
.fig { font-size: 8.2pt; color: var(--muted); margin: 1mm 0 4mm; } .small { font-size: 8.8pt; }
.refs li { font-size: 8.4pt; margin-bottom: 1mm; overflow-wrap: anywhere; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }
.box { border: 1px solid var(--line); border-radius: 2mm; padding: 2.5mm 3.5mm; background: var(--soft); font-size: 8.8pt; }
img.figure { display: block; width: 100%; max-height: 150mm; object-fit: contain; margin: 0 auto; break-inside: avoid; }
img.uc { max-height: 142mm; } img.erd { max-height: 185mm; } img.flow-svg { max-height: 135mm; margin-top: 3mm; }
.shots { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm; } .shots figure { margin: 0; break-inside: avoid; }
.shots img { width: 100%; height: 41mm; object-fit: cover; object-position: top; border: 1px solid var(--line); border-radius: 1.5mm; background: #f6f9f7; }
.shots .phone img { object-fit: contain; }
.shots figcaption { font-size: 7.8pt; color: var(--muted); margin-top: .5mm; }
.abbr { font-size: 8pt; color: var(--muted); margin-top: 4mm; line-height: 1.5; }
.toc { columns: 2; column-gap: 9mm; font-size: 8.8pt; } .toc a { display: flex; gap: 2mm; color: var(--ink); text-decoration: none; margin-bottom: .7mm; break-inside: avoid; }
.toc a i { flex: 1; border-bottom: 1px dotted #9bb3a4; margin-bottom: 1mm; } .toc a.p { font-weight: 800; color: var(--green); margin-top: 1.5mm; }
.part-page { break-before: page; break-after: page; padding-top: 75mm; } .part-page p { color: var(--green); font-weight: 800; letter-spacing: 2px; margin: 0; }
.part-page h1 { font-size: 30pt; line-height: 1.15; color: var(--deep); margin: 3mm 0 5mm; border-bottom: 1.5mm solid var(--amber); padding-bottom: 5mm; } .part-page p.d { color: var(--muted); font-weight: 400; letter-spacing: 0; }
pre { font-family: Consolas, monospace; font-size: 8pt; background: #f4f7f4; border: .3mm solid #dfe7df; border-radius: 1.5mm; padding: 2mm 3mm; white-space: pre-wrap; margin: 1.5mm 0 3mm; }
ol.steps li, ul.sm li { font-size: 8.9pt; margin-bottom: .8mm; }
.warn { border-left: 1.2mm solid #b3261e; background: #fbeeed; padding: 2mm 3mm; font-size: 8.6pt; margin: 2mm 0 3mm; }
.template { border: .4mm dashed #9bb3a4; border-radius: 2mm; padding: 2.5mm 3.5mm; margin: 2mm 0; font-size: 8.6pt; } .template p { margin: 1mm 0 6mm; color: #5d6b63; }
.appx td:first-child code { white-space: nowrap; font-size: 6.7pt; padding: 0; background: none; }
.appx h3 { font-size: 10pt; margin: 4mm 0 1.5mm; }
"""
heads, n = [], 0
def mark_any(m):
    global n
    n += 1; s = m.group(0)
    if s.startswith("<section"):
        l = re.search(r"<p>(.*?)</p><h1>(.*?)</h1>", s, re.S); heads.append((f"h{n}", f"{l[1]} · {l[2]}", True)); return s.replace("<section", f'<section id="h{n}"', 1)
    txt = re.sub(r"</?h2[^>]*>", "", re.sub(r'<span class="n">(.*?)</span>', r"\1&nbsp; ", s)); heads.append((f"h{n}", txt, False))
    return s.replace("<h2", f'<h2 id="h{n}"', 1)
t = re.sub(r'<section class="part-page">.*?</section>|<h2[^>]*>.*?</h2>', mark_any, t, flags=re.S)

def write(pages):
    toc = "".join(f'<a href="#{i}"{" class=p" if p else ""}><span>{x}</span><i></i><b>{pages.get(i, "")}</b></a>' for i, x, p in heads[1:])
    html = f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>Smart Campus Parking System – Final Report</title><link rel="stylesheet" href="../task8/doc.css"><style>{css}</style></head>\n<body>\n{t.replace("%%TOC%%", toc)}\n</body></html>\n'
    (HERE / "final_report.html").write_text(html, encoding="utf-8", newline="\n")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'final_report.pdf'}", (HERE / "final_report.html").as_uri()], check=True, capture_output=True, timeout=120)

def find_pages():  # follow the links of the contents list, which are in heading order
    import ctypes, pypdfium2.raw as c
    doc = pdfium.PdfDocument(str(HERE / "final_report.pdf"))
    out, ids = [], [i for i, _, _ in heads[1:]]
    for pg in range(1, 4):
        page = doc[pg]  # keep a reference while its links are read
        pos, link = ctypes.c_int(0), c.FPDF_LINK()
        while c.FPDFLink_Enumerate(page.raw, ctypes.byref(pos), ctypes.byref(link)):
            d = c.FPDFLink_GetDest(doc.raw, link)
            if d: out.append(c.FPDFDest_GetDestPageIndex(doc.raw, d) + 1)
    if len(out) < len(ids): sys.exit(f"{len(out)} contents links found, {len(ids)} expected")
    return dict(zip(ids, out))

write({})
write(find_pages())
assert find_pages()
print(len(pdfium.PdfDocument(str(HERE / "final_report.pdf"))), "pages;", len(heads), "headings;", list(find_pages().values()))
