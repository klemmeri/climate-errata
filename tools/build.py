"""Build Climate Errata entry pages and entries.json from data/register_rows.json.

Hand-written pages listed in CUSTOM are kept as they are; only their entries.json record is merged in.
Run from the repository root:  python3 tools/build.py
"""
import json, re, html, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
rows = json.load(open(ROOT / "data/register_rows.json"))
CUSTOM = json.load(open(ROOT / "data/custom_entries.json"))
ABOUT = json.load(open(ROOT / "data/about.json"))
DISPUTES = json.load(open(ROOT / "data/disputes.json"))  # our own summary of what the responsible party disputes (permission on file)

TYPE = {"Code": "code", "Observing data": "dataset", "Paper": "paper"}

def status(r):
    o, v = r["outcome"], r["verdict"]
    if o == "n/a":
        return ("known", "Already known") if "known" in v.lower() else ("clean", "No error found")
    if o.startswith("Fixed"):
        return "fixed", o
    if o in ("Confirmed", "Acknowledged", "Resolved", "Clarified"):
        return "acknowledged", o
    if o == "Disputed":
        return "disputed", "Disputed"
    if o == "Published":
        return "reported", "Published (preprint)"
    if o == "Public comment":
        return "reported", "Public comment"
    if o == "Being rechecked":
        return "reported", "Being rechecked"
    if o.startswith("Reported – no response"):
        return "reported", "Reported – no response"
    return "reported", "Reported (open)"

def badge(st, label):
    """Colour class of the status pill: silent cases get their own colour, everything else follows its status."""
    return "noreply" if label == "Reported – no response" else st

PARTY = {"code": "developers", "dataset": "data producer", "paper": "authors"}

def status_text(typ, label):
    """Plain-English status shown on the site; status_label stays the short code used by filters and feeds."""
    who = PARTY.get(typ, "authors")
    m = re.match(r"Fixed and released \((.+)\)", label)
    if m:
        return f"Fixed by the {who} and released ({m.group(1)})"
    return {
        "Fixed – released": f"Fixed by the {who} and released",
        "Fixed – not yet released": f"Fixed by the {who}, not yet in a release",
        "Fixed – in the literature": "Corrected in the published literature",
        "Acknowledged": f"Acknowledged by the {who}",
        "Confirmed": f"Confirmed by the {who}",
        "Resolved": f"Resolved with the {who}",
        "Clarified": f"Clarified by the {who}",
        "Disputed": f"Disputed by the {who}",
        "Reported (open)": f"Reported to the {who}, still open",
        "Reported – no response": f"Reported to the {who}, no reply after 3 weeks",
        "Published (preprint)": "Published as a preprint",
        "Public comment": "Posted as a public comment",
        "Being rechecked": "Being rechecked by us",
    }.get(label, label)

def sig(r):
    if r.get("S") is None:
        return "Not scored", None
    t = r["S"] + r["R"] + r["C"]
    return ("High" if t >= 5 else "Medium" if t >= 3 else "Low"), t

def why_box(r):
    """Short box under the title: why the entry has its rating (rule of 1 January 2027)."""
    w = r.get("why")
    if not w:
        return ""
    line = lambda k, label: f"<p><b>{label}</b> {doi_links(e(w[k]))}</p>" if w.get(k) else ""
    return (f'<aside class="whybox" aria-label="Why this rating"><p class="whyhead">Why it&rsquo;s rated {e(w["rating"])}</p>'
            + line("error", "What&rsquo;s wrong:") + line("use", "How widely used:") + line("holds", "What still holds:")
            + f'<p class="meta">Use checked {e(w["asof"])}. <a href="/about.html#significance">How we rate entries</a></p></aside>')

def slug(s):
    s = re.sub(r"\(.*?\)", "", s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return "-".join(s.split("-")[:6])

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,;()\[\]<>\"']+")

def find_dois(r):
    """All DOIs mentioned in a row: the target's own DOI (optional 'target_doi'), our notes, links."""
    text = " ".join(str(r.get(k) or "") for k in ("target_doi", "doi", "target", "found", "reported", "link", "verdict"))
    out = []
    for d in DOI_RE.findall(text):
        d = d.rstrip(".").lower()
        if d not in out:
            out.append(d)
    return out

def fix_rows(f):
    if not f:
        return ""
    return (f'<tr><th>Fixed on</th><td>{e(f["date"])}</td></tr>'
            f'<tr><th>Fixed in</th><td><a href="{e(f["fixed_in_url"])}">{e(f["fixed_in"])}</a></td></tr>'
            f'<tr><th>Affected versions</th><td>{e(f["affected"])}</td></tr>'
            f'<tr><th>Is the fix retroactive?</th><td>{e(f["scope"])}</td></tr>')

def doi_links(text):
    return re.sub(r"10\.5281/zenodo\.(\d+)", r'<a href="https://doi.org/10.5281/zenodo.\1">10.5281/zenodo.\1</a>', text)

e = html.escape
HEAD = open(ROOT / "tools/head.html").read()
FOOT = open(ROOT / "tools/foot.html").read()
GISCUS = open(ROOT / "tools/giscus.html").read()
from urllib.parse import quote as _q
def respond_box(target):
    url = "/report.html?kind=response&entry=" + _q(target, safe="")
    return ('<section class="respond" id="respond"><h2>Authors and producers: respond or object</h2>'
            '<p>If you are an author, data producer or developer of this work and you disagree with this finding, '
            'or think we have misread something, <a href="' + url + '">send us your response</a>. '
            'We review every response promptly. If it shows our finding is wrong, we correct or withdraw the entry openly '
            '(see <a href="/policies.html#corrections">Corrections</a>). If you would like your response shown on this page, '
            'it is published unedited, with or without your name as you prefer, and never without your permission. '
            'You can also reply publicly in the discussion below.</p></section>')

entries, seen = [], set()
for r in rows:
    sid = r.get("slug") or slug(r["target"])
    while sid in seen:
        sid += "-2"
    seen.add(sid)
    st, label = status(r)
    cls, tot = sig(r)
    summary = r["found"]
    entries.append(dict(id=sid, title=r["target"], target=r["target"], type=TYPE[r["area"]], status=st,
                        status_label=label, badge=badge(st, label), status_text=status_text(TYPE[r["area"]], label), significance=cls, reported=r["sd"], updated="2026-11-22",
                        summary=summary, verdict=r.get("verdict", ""), about=ABOUT.get(str(r["row"]), ""), dispute=DISPUTES.get(str(r["row"]), ""), fixed=(r.get("fix") or {}).get("date", ""), target_doi=(r.get("target_doi") or "").lower(), dois=find_dois(r)))
    links = []
    if r.get("link"):
        links.append(f'<a href="{e(r["link"])}">{e(r["link"])}</a>')
    if r.get("target_doi"):
        links.append(f'Discuss this DOI: <a href="/doi.html?doi={e(r["target_doi"])}">doi:{e(r["target_doi"])}</a>')
    if r.get("doi"):
        dlabel = "Our write-up on Zenodo (latest version)" if r["doi"].startswith("10.5281/zenodo.") else "DOI"
        links.append(f'{dlabel}: <a href="https://doi.org/{e(r["doi"])}">doi:{e(r["doi"])}</a>')
    scores = ""
    if tot is not None:
        scores = (f'<tr><th>Significance</th><td><strong>{cls}</strong> (Size {r["S"]} · Reach {r["R"]} · '
                  f'Consequence {r["C"]} = {tot} of 6)<div class="meta" style="margin-top:4px">Basis: {e(r["basis"])}</div></td></tr>')
    else:
        scores = f'<tr><th>Significance</th><td>{e(r.get("sig_note") or "Not scored (clean check or already-known issue)")}</td></tr>'
    fixrows = fix_rows(r.get("fix"))
    wf = ROOT / "data/writeups" / f"{sid}.html"
    writeup = (wf.read_text() if wf.exists() else
               '<p class="meta">A fuller write-up, with the evidence and reproduction code, will be added to this page. Questions and corrections are welcome below.</p>')
    _st = status_text(TYPE[r["area"]], label)
    _d = f"{_st}. {summary}" if _st else summary
    if len(_d) > 155:
        _d = _d[:154].rsplit(" ", 1)[0].rstrip(",;:–— ") + "…"
    _short = r["found"].split(";")[0].split(". ")[0].strip().rstrip(".")
    _t = r["target"] if (r.get("verdict", "").startswith(("No error", "Already known")) or len(_short) > 90) else f"{r['target']}: {_short}"
    page = f"""{HEAD.replace('%TITLE%', e(_t) + ' — Climate Errata').replace('%DESC%', e(_d))}
<main><div class="wrap">
<p class="meta"><a href="/">← Register</a></p>
<h1>{e(r['target'])}</h1>
<div class="meta"><span class="pill status st-{badge(st, label)}">{e(status_text(TYPE[r["area"]], label))}</span><span class="pill type">{TYPE[r['area']]}</span><a class="pill sig" href="/about.html#significance" title="How significance is scored">Significance: {cls}</a></div>
{why_box(r)}
{('<h2>What it is</h2>' + chr(10) + '<p>' + e(ABOUT[str(r["row"])]) + '</p>') if str(r["row"]) in ABOUT else ''}
<h2>Finding</h2>
<p>{e(r['found'])}</p>
{('<h2>What the authors dispute</h2>' + chr(10) + '<p class="dispute">' + e(DISPUTES[str(r['row'])]) + ' <span class="meta">(Our summary of their position; their own words are below.)</span></p>') if str(r['row']) in DISPUTES else ''}
<table class="facts">
<tr><th>Verdict</th><td>{e(r['verdict'])}</td></tr>
{scores}
<tr><th>Outcome</th><td>{e(r['outcome'] if r['outcome'] != 'n/a' else label)}</td></tr>
{fixrows}
<tr><th>Where reported</th><td>{doi_links(e(r['reported']))}{'<br>' + '<br>'.join(links) if links else ''}</td></tr>
<tr><th>Date</th><td>{e(r['date'])}</td></tr>
</table>
{writeup}
<section id="affected" data-entry="{sid}"></section><script src="/assets/affected.js" defer></script>
{respond_box(r["target"])}
{GISCUS}
</div></main>
{FOOT}"""
    (ROOT / "entries" / f"{sid}.html").write_text(page)

for c in CUSTOM:
    c["fixed"] = (c.get("fix") or {}).get("date", "")
    c.setdefault("about", ABOUT.get(c["id"], ""))
    c.setdefault("target_doi", "")
    c.setdefault("dois", [c["target_doi"]] if c["target_doi"] else [])
TOP = json.load(open(ROOT / "data/topics.json"))
for ent, r in zip(entries, rows):
    ent["topics"] = TOP["tags"].get(f"row:{r['row']}", [])
for c in CUSTOM:
    c["topics"] = TOP["tags"].get(f"custom:{c['id']}", [])
for c in CUSTOM:
    c["status_text"] = status_text(c.get("type", "paper"), c.get("status_label", ""))
entries += CUSTOM
json.dump(entries, open(ROOT / "entries.json", "w"), indent=1, ensure_ascii=False)
print(len(entries), "entries")


# ---- Site updates page and feed (changes to the site itself, not errata) ----
from email.utils import format_datetime as _fd
from datetime import datetime as _dt, timezone as _tz
UP = json.load(open(ROOT / "data/site_updates.json"))["updates"]
items = "".join(
    f'<article class="entry" id="u{i}"><h3>{e(u["title"])}</h3><div class="meta"><span>{e(u["date"])}</span></div>'
    f'<p style="margin:8px 0 0">{e(u["text"])}</p></article>' for i, u in enumerate(UP))
body = f"""<h1>Site updates</h1>
<p class="lede">Changes to the Climate Errata website itself: new features, new pages and changes to how it works. Updates to the errata are in the <a href="/">register</a> and its <a href="/feed.xml">feed</a>.</p>
<p class="meta" style="display:block"><a href="/site-updates.xml">RSS feed of site updates</a> · Suggestions for the site are welcome through <a href="/report.html?kind=comment">Write to us</a>.</p>
{items}"""
(ROOT / "updates.html").write_text(
    HEAD.replace("%TITLE%", "Site updates — Climate Errata").replace("%DESC%", "Changes to the Climate Errata website itself.")
    + "\n<main><div class=\"wrap\">\n" + body + "\n</div></main>\n" + FOOT)
SITE = "https://climateerrata.org"
rss = ['<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Climate Errata: site updates</title>'
       f'<link>{SITE}/updates.html</link><description>Changes to the Climate Errata website itself</description><language>en</language>']
for i, u in enumerate(UP):
    d = _fd(_dt.fromisoformat(u["date"] + "T00:00:00+00:00").astimezone(_tz.utc))
    rss.append(f'<item><title>{e(u["title"])}</title><link>{SITE}/updates.html#u{i}</link><guid isPermaLink="false">site:{e(u["date"])}:{e(u["title"])}</guid>'
               f'<pubDate>{d}</pubDate><description>{e(u["text"])}</description></item>')
rss.append("</channel></rss>\n")
(ROOT / "site-updates.xml").write_text("".join(rss))
print(len(UP), "site updates")


# ---- What we checked (papers by side; datasets; code) ----
CK = json.load(open(ROOT / "data/checked.json"))
OUT = {"clean": "No error found", "nomaterial": "No material error found", "reviewed": "Method reviewed, not rerun; no material error found", "inprint": "Already known, corrected or challenged in print",
       "flagged": "Error found (see register)", "minor": "Minor error found", "withauthors": "Finding sent to the authors", "inprogress": "Check not finished"}
SIDE = {"mainstream": "Mainstream findings", "questioning": "Papers questioning mainstream findings"}
def _cnt(items, outs, side=None):
    return sum(p.get("count", 1) for p in items if p["outcome"] in outs and (side is None or p.get("side") == side))
def _tab(t):
    if not t: return ""
    row = lambda c, r: "<tr>" + "".join(f"<{c}>{e(x)}</{c}>" for x in r) + "</tr>"
    return (f'<div class="tablewrap"><table class="data"><caption>{e(t["caption"])}</caption>' + row("th", t["head"])
            + "".join(row("td", r) for r in t["rows"]) + "</table></div>")
import unicodedata as _ud
def _az(p):
    """Alphabetical key: ignores case and accents, and a leading symbol; same name goes by year."""
    return re.sub(r"[^a-z0-9 ]+", "", _ud.normalize("NFD", p["cite"]).encode("ascii", "ignore").decode().lower()).strip()
_ids = {}
def _anchor(p):
    """Stable link target for an item on What we checked, e.g. checked.html#zhuang-et-al-2026-agu-advances."""
    if id(p) not in _ids:
        k = "-".join(re.sub(r"[^a-z0-9]+", "-", p["cite"].lower()).strip("-").split("-")[:7]); n = 2; base = k
        while k in _ids.values():
            k = f"{base}-{n}"; n += 1
        _ids[id(p)] = k
    return _ids[id(p)]
def _li(p):
    link = f'<a href="https://doi.org/{e(p["doi"])}">{e(p["cite"])}</a>' if p.get("doi") else (f'<a href="{e(p["entry"])}">{e(p["cite"])}</a>' if p.get("entry") else e(p["cite"]))
    rep = p.get("reporting")
    reps = ""
    if rep:
        reps = (f' <span class="rep rep-{e(rep["verdict"])}"><strong>How it was reported: {REP[rep["verdict"]]}.</strong>'
                f'{(" " + e(rep["note"])) if rep.get("note") else ""}</span>')
    return (f'<li{f' id="{_anchor(p)}"' if "cite" in p and p["outcome"] != "flagged" else ""}>{link}: {e(p["topic"])}. <strong>{OUT[p["outcome"]]}</strong>'
            f'{(". " + e(p["note"])) if p.get("note") else ""}{(' <a href="' + e(p["link"][1]) + '">' + e(p["link"][0][0].upper() + p["link"][0][1:]) + "</a>.") if p.get("link") else ""}{reps}{_tab(p.get("table"))}</li>')
REP = {"accurate": "accurately", "mixed": "mixed (some coverage overstated or misread the result)", "misreported": "widely misreported", "understated": "understated in coverage"}
HDR = '<tr><th></th><th>Finished checks</th><th>No error / no material error</th><th>Already known or in print</th><th>Error found or sent to authors</th><th>Not finished</th></tr>'
def _row(label, items, side=None):
    return (f'<tr><th>{label}</th><td>{_cnt(items, ["clean","nomaterial","reviewed","inprint","minor","flagged","withauthors"], side)}</td>'
            f'<td>{_cnt(items, ["clean","nomaterial","reviewed"], side)}</td><td>{_cnt(items, ["inprint"], side)}</td>'
            f'<td>{_cnt(items, ["minor","flagged","withauthors"], side)}</td><td>{_cnt(items, ["inprogress"], side)}</td></tr>')
# flagged datasets and code that are public: from the register
def _flagged(area, ctype):
    out = []
    for ent, r in zip(entries[:len(rows)], rows):
        if r["area"] == area and str(r.get("verdict", "")).startswith("Real"):
            out.append({"cite": ent["title"], "topic": ent["status_label"], "outcome": "flagged", "entry": f"/entries/{ent['id']}.html"})
    for c in CUSTOM:
        if c.get("type") == ctype:
            out.append({"cite": c["title"], "topic": c.get("status_label", c.get("status", "")), "outcome": "flagged", "entry": f"/entries/{c['id']}.html"})
    return out
DS = _flagged("Observing data", "dataset") + CK["datasets"]
CO = _flagged("Code", "code") + CK["code"]
papers = CK["papers"]
def _section(items, title):
    named = sorted((p for p in items if "cite" in p), key=_az)
    s = ""
    fl = [p for p in named if p["outcome"] == "flagged"]
    ok = [p for p in named if p["outcome"] not in ("flagged", "minor")]
    mi = [p for p in named if p["outcome"] == "minor"]
    if ok:
        s += f"<h3>{title}: no error, no material error, or already known</h3><ul>" + "".join(_li(p) for p in ok) + "</ul>"
    if mi:
        s += f"<h3>{title}: minor errors (scored Low, so not on the register)</h3><ul>" + "".join(_li(p) for p in mi) + "</ul>"
    if fl:
        s += f"<h3>{title}: errors found (register entries, with current status)</h3><ul>" + "".join(
            f'<li><a href="{e(p["entry"])}">{e(p["cite"])}</a> &mdash; {e(p["topic"])}</li>' for p in fl) + "</ul>"
    return s
plis = ""
for sd in SIDE:
    ps = sorted((p for p in papers if "cite" in p and p.get("side") == sd), key=_az)
    if ps:
        plis += f"<h3>{SIDE[sd]}</h3><ul>" + "".join(_li(p) for p in ps) + "</ul>"
body = f"""<h1>What we checked</h1>
<p class="lede">Papers, datasets and code we have checked, with the outcome, whether or not we found an error. Papers from the systematic screen that began in December 2026 are counted rather than listed when no material error is found. What we choose to check, and why, is explained on the <a href="/about.html#selection">How it works</a> page.</p>
<p>Being on this page is not a criticism. We choose papers that contain something we can test, and most of the checks we have finished found no error, or none that mattered. Each paper's result is given beside it.</p>
<p>For some papers we also compare the paper with its press release and the main news coverage, and note under <strong>How it was reported</strong> whether the headline claims matched what the paper\'s numbers support. We flag overstatement and understatement alike. This is a note on coverage, not a finding against the paper.</p>
<p class="meta" style="display:block">When we find a possible error, the authors, data producers or developers hear about it first. Until they reply or three weeks pass, such items are counted here but not named; then they are added by name with a link to their register entry. <a href="#papers">Papers</a> · <a href="#datasets">Datasets</a> · <a href="#code">Code</a></p>
<div class="searchbar" id="findbar" hidden><input id="find" type="search" placeholder="Find a name on this page, e.g. Zhuang or MetPy" aria-label="Find a name on this page" autocomplete="off"></div>
<p class="meta" id="findn" aria-live="polite"></p>
<h2 id="papers">Papers</h2>
<p>Each list is in alphabetical order. Papers taken up in our systematic screening since 22 November 2026. Papers questioning mainstream climate findings are tested with the same methods and standards as the rest. The numbers are small, so the proportions say little yet. "Method reviewed, not rerun" means we read the methods and found nothing that called for a rerun; it is a lighter check than "no error found", which means we reproduced or tested the result.</p>
<p>The table covers that screening only. {sum(1 for x in entries if x["type"]=="paper")-_cnt(papers,["flagged"])} more papers on the register were checked separately, so the home page shows a higher total.</p>
<table class="facts">{HDR}{_row(SIDE["mainstream"], papers, "mainstream")}{_row(SIDE["questioning"], papers, "questioning")}</table>
{plis}
<h2 id="datasets">Datasets</h2>
<p>Observing and gridded datasets checked since our audits began in {e(CK["other_since"])}. These checks were not a random sample: we went looking where errors are most likely, such as instrument changes and sudden changes in the number of reporting stations. The share with errors therefore says nothing about how often datasets in general contain errors.</p>
<table class="facts">{HDR}{_row("Datasets", DS)}</table>
{_section(DS, "Datasets")}
<h2 id="code">Code</h2>
<p>Climate software checked since our audits began in {e(CK["other_since"])}. A line may cover several related packages checked together. These checks were not a random sample either: we chose the most widely used packages and the parts of them most likely to go wrong, such as statistical defaults, edge cases and recently changed code. The share with errors therefore says nothing about how often climate software in general contains errors.</p>
<table class="facts">{HDR}{_row("Code", CO)}</table>
{_section(CO, "Code")}"""
FIND = """<script>
(()=>{const f=s=>s.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,''),b=document.getElementById('findbar'),q=document.getElementById('find'),n=document.getElementById('findn');
const L=[...document.querySelectorAll('main h3+ul>li')].map(l=>[l,f(l.textContent)]),H=[...document.querySelectorAll('main h3+ul')].map(u=>[u,u.previousElementSibling]);
b.hidden=false;q.addEventListener('input',()=>{const w=f(q.value).split(/\\s+/).filter(Boolean);let c=0;
for(const [l,t] of L){const ok=w.every(x=>t.includes(x));l.hidden=!ok;c+=ok;}
for(const [u,h] of H)h.hidden=u.hidden=![...u.children].some(l=>!l.hidden);
document.querySelectorAll('main h2,main h2~p,main table.facts').forEach(x=>x.hidden=w.length>0);
n.textContent=w.length?(c?c+(c===1?' match':' matches'):'No match on this page.'):'';});})();
</script>
"""
(ROOT / "checked.html").write_text(
    HEAD.replace("%TITLE%", "What we checked — Climate Errata").replace("%DESC%", "Papers, datasets and code checked, with the outcome, including those with no error.")
    + "\n<main><div class=\"wrap\">\n" + body + "\n</div></main>\n" + FOOT.replace("</body>", FIND + "</body>"))
_page = (ROOT / "checked.html").read_text()
_idx = [dict(id=_anchor(x), cite=x["cite"], topic=x.get("topic", ""), result=OUT[x["outcome"]], note=x.get("note", ""), doi=x.get("doi", ""), type=k)
        for k, l in (("paper", CK["papers"]), ("dataset", CK["datasets"]), ("code", CK["code"])) for x in l
        if "cite" in x and x["outcome"] != "flagged" and f'id="{_anchor(x)}"' in _page]   # only what the page itself shows
json.dump(_idx, open(ROOT / "checked.json", "w"), indent=1, ensure_ascii=False)
print(len(DS), "datasets,", len(CO), "code lines on checked.html")


# ---------------------------------------------------------------- Topics pages
TNAME = dict(TOP["topics"]); SUBS = {k: v for k, v in TOP["subtopics"].items()}
def _top(tags): return {t.split("/")[0] for t in tags}
def _sub(tags, k): return next((t.split("/")[1] for t in tags if t.startswith(k + "/")), "")
items = []
for ent in entries:
    items.append(dict(kind="entry", tags=ent.get("topics", []), html=(
        f'<article class="entry"><h3><a href="/entries/{e(ent["id"])}.html">{e(ent["title"])}</a></h3>'
        f'<div class="meta"><span class="pill status st-{e(ent.get("badge") or ent["status"])}">{e(ent.get("status_text") or ent["status_label"])}</span><span class="pill type">{e(ent["type"])}</span>'
        f'<span class="pill sig">Significance: {e(ent["significance"])}</span><span>Reported {e(ent["reported"])}</span></div>'
        f'<p style="margin:6px 0 0">{e(ent["summary"])}</p></article>'),
        sigo={"High": 3, "Medium": 2, "Low": 1}.get(ent["significance"], 0), date=ent["reported"]))
for kind, lst in (("paper", CK["papers"]), ("dataset", CK["datasets"]), ("code", CK["code"])):
    for pp in lst:
        if "cite" not in pp or pp["outcome"] == "flagged":
            continue
        items.append(dict(kind=kind, tags=TOP["tags"].get(f"{kind}:{pp['cite']}", []), html=_li(pp), out=pp["outcome"]))
def _block(its):
    ents = sorted([i for i in its if i["kind"] == "entry"], key=lambda i: (-i["sigo"], i["date"]), reverse=False)
    ents = sorted(ents, key=lambda i: (-i["sigo"], "".join(chr(255 - ord(ch)) for ch in i["date"])))
    chk = [i for i in its if i["kind"] != "entry"]
    h = ""
    if ents:
        h += "".join(i["html"] for i in ents)
    if chk:
        h += (f'<details class="chk"><summary><span class="arr" aria-hidden="true">▸</span> Show {len(chk)} other check{"s" if len(chk) != 1 else ""} (no error, a minor error, or already known)</summary><ul>'
              + "".join(i["html"] for i in chk) + "</ul></details>")
    return h or '<p class="meta">Nothing here yet.</p>'
import os
os.makedirs(ROOT / "topics", exist_ok=True)
tiles = []
for k, name in TOP["topics"]:
    its = [i for i in items if k in _top(i["tags"])]
    ne = sum(1 for i in its if i["kind"] == "entry"); nh = sum(1 for i in its if i["kind"] == "entry" and i["sigo"] == 3)
    nc = len(its) - ne
    tiles.append(f'<a class="tile" href="/topics/{k}.html"><b>{e(name)}</b><span>{ne} register entr{"y" if ne == 1 else "ies"}'
                 f'{f" · <i>{nh} High</i>" if nh else ""} · {nc} other checks</span></a>')
    if k in SUBS:
        body = ""
        nav = "".join(f'<a href="#{sk}">{e(sn)} <span>({sum(1 for i in its if _sub(i["tags"], k) == sk)})</span></a>' for sk, sn in SUBS[k] if any(_sub(i["tags"], k) == sk for i in its))
        for sk, sn in SUBS[k]:
            sub = [i for i in its if _sub(i["tags"], k) == sk]
            if sub:
                body += f'<h2 id="{sk}">{e(sn)}</h2>' + _block(sub)
        rest = [i for i in its if not _sub(i["tags"], k)]
        if rest:
            body += '<h2 id="other">Other</h2>' + _block(rest)
        body = f'<nav class="jump" aria-label="Sections on this page"><b>Jump to a section:</b>{nav}</nav>' + body
    else:
        body = _block(its)
    page = (f'<p class="meta"><a href="/topics/">← All topics</a></p><h1>{e(name)}</h1>'
            f'<p class="lede">{ne} register entr{"y" if ne == 1 else "ies"} and {nc} other checked papers, datasets and code on this topic. '
            f'Register entries come first, most significant first; the full lists are on the <a href="/">register</a> and <a href="/checked.html">What we checked</a>.</p>' + body)
    (ROOT / "topics" / f"{k}.html").write_text(HEAD.replace("%TITLE%", e(name) + " — Climate Errata").replace("%DESC%", e("Register entries and checks on " + name))
        + '\n<main><div class="wrap">\n' + page + "\n</div></main>\n" + FOOT)
idx = ('<h1>Topics</h1><p class="lede">Everything on the site by subject: register entries, papers, datasets and code we checked. '
       'An item can appear under up to two topics.</p><div class="tiles">' + "".join(tiles) + "</div>")
(ROOT / "topics" / "index.html").write_text(HEAD.replace("%TITLE%", "Topics — Climate Errata").replace("%DESC%", "Climate Errata entries and checks by topic.")
    + '\n<main><div class="wrap">\n' + idx + "\n</div></main>\n" + FOOT)
print(len(TOP["topics"]), "topic pages")

# ---------------------------------------------------------------- one-line activity summary (home page)
def _activity_line():
    import json as _j
    reg = _j.loads((ROOT / "data" / "register_rows.json").read_text())
    ck = _j.loads((ROOT / "data" / "checked.json").read_text())
    n = lambda xs: sum(int(x.get("count", 1)) for x in xs)
    ents = _j.loads((ROOT / "entries.json").read_text())
    # Every check ends up in exactly one row. Problems are counted from the register itself, so the
    # 'flagged' items in checked.json (the same problems, listed by name) are left out here.
    kinds = (("papers", "paper"), ("datasets", "dataset"), ("code", "code"))
    cnt = lambda k, outs: n([x for x in ck[k] if x.get("outcome") in outs])
    lines = [("No error, or none that mattered", ("clean", "nomaterial", "reviewed")),
             ("Already known, corrected or challenged in print", ("inprint",)),
             ("A small error, too minor to publish as a problem", ("minor",)),
             ("Sent to the authors and waiting, or not finished", ("withauthors", "inprogress"))]
    grid = [(lab, [cnt(k, outs) for k, _ in kinds]) for lab, outs in lines]
    prob = [sum(1 for x in ents if x["type"] == t) for _, t in kinds]
    known = {"clean", "nomaterial", "reviewed", "inprint", "minor", "withauthors", "inprogress", "flagged"}
    assert all(x.get("outcome") in known for k, _ in kinds for x in ck[k]) and sum(prob) == len(ents)
    grid.append(("<strong>A problem we found and published</strong>", prob))
    total = [sum(v[i] for _, v in grid) for i in range(3)]
    papers_ = [x["target"].split("(")[0].strip() for x in ents if x["type"] == "paper"]
    assert len(set(papers_)) == len(papers_), "two entries on one paper: change the home page sentence"
    tr = lambda lab, v, t="td": f"<tr><th>{lab}</th>" + "".join(f"<{t}>{x}</{t}>" for x in v) + "</tr>"
    fixed = sum(1 for x in ents if x.get("status") == "fixed")
    return (f'<!--ACTIVITY--><p class="note activity">Since November 2026 we have started {sum(total)} checks of papers, '
            f'datasets and software. So far, {grid[0][1][0] + grid[0][1][1] + grid[0][1][2]} turned up no error, or none that mattered. '
            f'We found and published {len(ents)} problems: one each in {prob[0]} papers, {prob[1]} in datasets and {prob[2]} in software. '
            f'{fixed} of the {len(ents)} have since been fixed.</p>'
            '<div class="tablewrap"><table class="facts counts">'
            + tr("What we found", ["Papers", "Datasets", "Software", "All"], "th")
            + "".join(tr(lab, v + [sum(v)]) for lab, v in grid)
            + tr("All checks", total + [sum(total)]) + '</table></div>'
            '<p style="margin:0 0 8px"><a href="/checked.html">What we checked</a> has the results, including the ones with no error.</p><!--/ACTIVITY-->')

import re as _re
_idx = ROOT / "index.html"
_t = _idx.read_text()
_line = _activity_line()
if "<!--ACTIVITY-->" in _t:
    _t = _re.sub(r"<!--ACTIVITY-->.*?<!--/ACTIVITY-->", lambda m: _line, _t, flags=_re.S)
else:
    _t = _t.replace('<div class="stats" id="stats"></div>', _line + '\n<div class="stats" id="stats"></div>', 1)
_idx.write_text(_t)
