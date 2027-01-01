"""Build error-types.html (what kinds of errors are on the register) from entries.json + data/error_types.json.

Run after build.py. Every register entry that reports a problem needs one main type in data/error_types.json
("labels": {entry id: type key}); the script stops and names any entry without one, so the page can't fall behind.
"""
import json, html, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
e = html.escape
T = json.loads((ROOT / "data/error_types.json").read_text())
ENT = [x for x in json.loads((ROOT / "entries.json").read_text()) if x["status"] not in ("clean", "known") and x["status_label"] not in ("Clarified", "Being rechecked")]
CLAR = [x for x in json.loads((ROOT / "entries.json").read_text()) if x["status_label"] == "Clarified"]
LAB = T["labels"]
bad = [f'{x["id"]} ({x["type"]})' for x in ENT if LAB.get(x["id"]) not in {k for k, *_ in T["types"][x["type"]]}]
if bad:
    sys.exit("error_types.json: no valid type for: " + "; ".join(bad))
stale = set(LAB) - {x["id"] for x in ENT}
if stale:
    print("note: labels without a register entry:", ", ".join(sorted(stale)))

def section(typ, title, intro):
    its = [x for x in ENT if x["type"] == typ]
    groups = [(k, n, d, sorted((x for x in its if LAB[x["id"]] == k), key=lambda x: x["title"].lower())) for k, n, d in T["types"][typ]]
    groups = sorted((g for g in groups if g[3]), key=lambda g: (-len(g[3]), g[1]))
    top = max(len(g[3]) for g in groups)
    out = [f'<h2 id="{typ}">{title}: {len(its)} entries</h2>', f"<p>{intro}</p>", '<div class="et">']
    for k, n, d, xs in groups:
        li = "".join(f'<li><a href="/entries/{x["id"]}.html">{e(x["title"])}</a></li>' for x in xs)
        out.append(f'<details><summary><span class="et-n">{e(n)}</span><span class="et-b"><i style="width:{100*len(xs)/top:.1f}%"></i>'
                   f'<b>{len(xs)}</b></span></summary><div class="et-d"><p>{e(d)}</p><ul>{li}</ul></div></details>')
    return "\n".join(out + ["</div>"])

CSS = """<style>
.et{border-top:1px solid var(--line);margin:12px 0 8px}
.et details{border-bottom:1px solid var(--line)}
.et summary{display:grid;grid-template-columns:minmax(0,19em) 1fr;gap:4px 16px;align-items:center;padding:10px 4px;cursor:pointer;list-style:none;min-height:44px}
.et summary::-webkit-details-marker{display:none}
.et summary:hover .et-n{text-decoration:underline}
.et summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.et-n{font-weight:600;font-size:16px;line-height:1.35}
.et-n::before{content:"\\25B8";display:inline-block;width:1.1em;color:var(--muted)}
.et details[open] .et-n::before{content:"\\25BE"}
.et-b{display:flex;align-items:center;gap:8px;padding-right:2.4em}
.et-b i{display:block;height:20px;min-width:4px;background:var(--accent);border-radius:0 4px 4px 0;flex:none}
.et-d{padding:0 4px 12px 1.3em;font-size:15.5px}
.et-d p{margin:0 0 8px;color:var(--muted)}
.et-d ul{margin:0;padding-left:20px}
@media(max-width:600px){.et summary{grid-template-columns:1fr}.et-b{padding-left:1.3em}}
</style>"""

import datetime, zoneinfo
_d = datetime.datetime.now(zoneinfo.ZoneInfo("Pacific/Honolulu"))
asof = f"{_d.day} {_d:%B %Y}"

clar = ("<p>Not in the charts: " + ", ".join(f'<a href="/entries/{x["id"]}.html">{e(x["title"])}</a>' for x in CLAR)
        + ". The authors clarified the wording, and we don't count it as an error.</p>\n") if CLAR else ""

page = f"""{CSS}
<h1>What kinds of errors we find</h1>
<p class="lede">Every problem on the <a href="/">register</a>, sorted by its main type. Select a bar to see what the type means and which entries are in it.</p>
<p class="note"><strong>These are the errors we have found. They are not a measure of how common each type is in climate science.</strong> The papers, datasets and code were not a random sample, and we look hardest for statistical problems, so we find more of those. <a href="/about.html#selection">How we choose what to check</a>.</p>
{section("paper", "Papers", "Disputed entries are included; the authors' view is on each entry's page. A problem listed here does not always change the paper's main conclusion.")}
{section("dataset", "Datasets", "Most of these come from changes in the instruments or stations behind the record.")}
{section("code", "Code", "Software packages and model code. Many of these have since been fixed.")}
<h2 id="how">How entries are sorted</h2>
<p>Each entry gets one type, the problem that matters most for its main result, although some have more than one. {e(T["method"])} If you think an entry is in the wrong group, <a href="/report.html">write to us</a>.</p>
{clar}<p>The charts are rebuilt from the register whenever an entry is added or changed. Last rebuilt {asof}.</p>"""

HEAD = (ROOT / "tools/head.html").read_text()
FOOT = (ROOT / "tools/foot.html").read_text()
(ROOT / "error-types.html").write_text(
    HEAD.replace("%TITLE%", "What kinds of errors we find — Climate Errata").replace("%DESC%", "Problems on the Climate Errata register in papers, datasets and code, counted by type of error.")
    + '\n<main><div class="wrap">\n' + page + "\n</div></main>\n" + FOOT)

# link from the top of the What we checked page (build.py rewrites that page, so this runs after it); the home page is left alone
chk = ROOT / "checked.html"
t = chk.read_text()
if "/error-types.html" not in t:
    a = "<p>Being on this page is not a criticism."
    assert t.count(a) == 1, "checked.html has changed"
    t = t.replace(a, '<p class="note"><strong><a href="/error-types.html">What kinds of errors we find</a></strong>: bar charts of the problems on the register, sorted by type.</p>\n' + a)
    chk.write_text(t)
print("error-types.html:", len(ENT), "entries sorted")
