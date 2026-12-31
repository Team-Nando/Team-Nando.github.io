#!/usr/bin/env python3
"""Builds the website into dist/ using only the Python standard library.

    python build.py                      build dist/
    python build.py --preview FILE.html  also write the whole site as one file
    python update_lists.py               first copy the lists from the Google Sheets

Page text is in pages/, the lists of papers, reports and talks in content/, styles and photos in static/.
"""
import base64, csv, hashlib, html, json, re, shutil, sys
from datetime import datetime
from pathlib import Path
from update_lists import sheet_url

ROOT = Path(__file__).parent
SITE = "https://team-nando.github.io/"
NAME = "Prof Luis(Nando) Ochoa"
# The menu: (page, page title, sub-pages). Without a page, the item only shows or hides its sub-pages. SHORT holds shorter labels for the menu.
MENU = [
    ("index", "Home", []),
    ("courses-and-webinars", "Courses and Webinars", []),
    (None, "Research", [("projects", "Projects"), ("research-team", "Research Team"), ("team-awards", "Team Awards"),
                              ("past-team-members", "Past Team Members")]),
    (None, "Publications and Talks", [("journal-papers", "Journal Papers"), ("conference-papers", "Conference Papers"),
                                      ("technical-reports", "Technical Reports"), ("phdmphil-theses", "PhD/MPhil Theses"),
                                      ("invited-talks-webinars-and-tutorials", "Invited Talks, Webinars and Tutorials")]),
    ("research-tools", "Research Tools", []),
    ("phd-opportunities", "PhD Opportunities", []),
    ("ieee-pes-distinguished-lecturer-program-dlp", "IEEE PES Distinguished Lecturer Program (DLP)", []),
    ("brief-cv", "Brief CV", []),
    ("contact", "Contact", []),
]
SHORT = {"invited-talks-webinars-and-tutorials": "Invited Talks", "ieee-pes-distinguished-lecturer-program-dlp": "Distinguished Lecturer"}
FOOTER = [("Research Gate", "https://www.researchgate.net/profile/Luisnando_Ochoa"), ("GitHub", "https://github.com/Team-Nando"), ("LinkedIn", "http://www.linkedin.com/in/lochoa"),
          ("Google Scholar", "http://scholar.google.co.uk/citations?user=IGLh94kAAAAJ"), ("Scopus", "http://www.scopus.com/authid/detail.url?authorId=9743335100")]
MOVED = {"publications": "journal-papers", "research": "projects"}  # old addresses: the pages they now lead to
PAGES = dict(p for s, t, sub in MENU for p in [(s, t), *sub] if p[0])
esc = html.escape


def rows(name):
    with open(ROOT / "content" / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def link(cell):
    """The first link in a table cell, as (label, address)."""
    m = re.search(r"\[([^\[\]]+)\]\(((?:[^()\s]|\([^()]*\))+)\)", cell)
    return (m[1], m[2]) if m else None


def links_in(cell):
    """All links in a table cell, as (label, address)."""
    return re.findall(r"\[([^\[\]]+)\]\(((?:[^()\s]|\([^()]*\))+)\)", cell)


def name_of(cell):
    return link(cell)[0] if link(cell) else cell


def is_final(title):
    return bool(re.search(r"final (report|deliverables)", title, re.I))


def slug(text):
    return re.sub(r"\W+", "-", text.lower()).strip("-")[:50].strip("-")


def find_link(cells, label=None):
    """The first address in some table cells, or the one with this label."""
    found = [link(c) for c in cells if link(c)]
    return next((u for t, u in found if label in (None, t)), "")


def warn(text):
    print(f"::warning title=Check the website::{text}")


def talks():
    """All talks. more-recordings.csv adds a talk, or a video that the talk with the same title and date lacks."""
    out = [r[:] for r in rows("invited-talks-webinars-and-tutorials")[1:]]
    for m in rows("more-recordings")[1:]:
        same = next((r for r in out if (r[2].lower(), r[5]) == (m[2].lower(), m[5])), None)
        if same is None:
            out.append(m)
        elif not link(same[8]):
            same[8] = m[8]
    return sorted(out, key=when, reverse=True)


def pick(items, column, wanted):
    """The item chosen in home.json, found by its link or, if that changed, by its title. Numbers in the sheets may change."""
    linked = [r for r in items if link(r[column])]
    found = (next((r for r in linked if link(r[column])[1] == wanted["link"]), None)
             or next((r for r in linked if r[2].lower() == wanted["title"].lower()), None))
    if not found:
        warn(f"'{wanted['title']}' in content/home.json is no longer in the lists, so Home leaves it out")
    return found


def with_year(papers):
    """(paper, year). Papers marked Accepted take the year of the conference, or of the paper listed before them."""
    year = ""
    for r in papers:
        found = re.match(r"(?:19|20)\d\d\b", r[4]) or re.search(r"\b(?:19|20)\d\d\b", r[3])
        year = found[0] if found else year
        yield r, year or "Earlier"


def entries(name):
    """The items of a long list, as dictionaries: title, link, by, where, date, year, group, more links."""
    out = []
    items = talks() if name.startswith("invited") else rows(name)[1:]
    for r, year in with_year(items) if name.endswith("papers") else ((r, "") for r in items):
        if name == "technical-reports":
            project = {"EDGE": "Project EDGE"}.get(name_of(r[4]), name_of(r[4]))
            out.append(dict(n=r[0], t=r[2], u=find_link([r[3]]), by=r[1], at=name_of(r[5]), au=find_link([r[5]]), d=r[6], y=r[6][-4:], g=project, gu=find_link([r[4]]),
                            more=links_in(r[3]) if len(links_in(r[3])) > 1 else []))
        elif name.startswith("invited"):
            links = [x for x in (link(r[8]), link(r[7])) if x]
            kind = r[3] + ("" if r[6] == "English" else f", in {r[6]}")
            out.append(dict(n=r[0], t=r[2], u=links[0][1] if links else "", by=r[1], at=f"{kind}. {r[4]}", d=r[5], y=r[5][-4:], g=r[5][-4:],
                            more=([("Video", link(r[8])[1])] if link(r[8]) else []) + ([("Slides", link(r[7])[1])] if link(r[7]) else [])))
        else:
            links = [link(c) for c in r[5:] if link(c)]
            out.append(dict(n=r[0], t=r[2], u=links[0][1] if links else "", by=r[1], at=r[3], d=r[4], y=year, g=year, more=links))
    if name == "technical-reports":  # within a project, the final report first
        out.sort(key=lambda x: not is_final(x["t"]))
    return out


def listing(name):
    """A long list with a search box and filters, grouped by year, or by project for the reports."""
    items = entries(name)
    order = [x["g"] for x in sorted(items, key=lambda x: -int(x["y"]))] if name == "technical-reports" else [x["g"] for x in items]
    groups = list(dict.fromkeys(order))
    by_project = name == "technical-reports"

    def options(values, every):
        return f'<option value="">{every}</option>' + "".join(f"<option>{esc(v)}</option>" for v in values)

    def item(x):
        title = f'<a href="{esc(x["u"])}">{esc(x["t"])}</a>' if x["u"] else esc(x["t"])
        more = "".join(f'<a href="{esc(u)}" aria-label="{esc(t)}: {esc(x["t"])}">{esc(t)}</a>' for t, u in x["more"])
        return (f'<li class="r" data-g="{esc(x["g"])}" data-y="{x["y"]}" data-m="{esc(" ".join(t for t, _ in x["more"]))}"><div><h4>{number(x)}{title}</h4><p>{esc(x["by"])}</p></div>'
                f'<p>{place(x)}</p><p class="d">{esc(x["d"])}</p>{f"<p class=get>{more}</p>" if more else ""}</li>')

    def number(x):
        return f'<span class="n">{esc(x["n"])}</span>' if x["n"] else ""

    def place(x):
        return f'<a href="{esc(x["au"])}">{esc(x["at"])}</a>' if x.get("au") else esc(x["at"])
    site = {x["g"]: x["gu"] for x in items if x.get("gu")}  # project websites
    selects = f'<label>Project<select class="f-g">{options(sorted(groups, key=str.lower), "All projects")}</select></label>' if by_project else ""
    if name.startswith("invited"):
        selects += f'<label>Show<select class="f-m">{options(["Video", "Slides"], "All talks")}</select></label>'
    selects += f'<label>Year<select class="f-y">{options(sorted({x["y"] for x in items}, reverse=True), "All years")}</select></label>'
    body = "".join(f'<section class="g"><h3 id="{"list-" + slug(g)}">{esc(g)}{f"<a href={chr(34)}{esc(site[g])}{chr(34)} aria-label={chr(34)}Website of {esc(g)}{chr(34)}>Website</a>" if g in site else ""}</h3><ul>{"".join(item(x) for x in items if x["g"] == g)}</ul></section>' for g in groups)
    return (f'<div class="lister"><p class="source"><a href="{sheet_url(name)}">Open this list as a spreadsheet</a></p><form class="filter" role="search"><label>Search this list<input class="f-s" type="search" placeholder="Title, name or place" autocomplete="off"></label>{selects}</form>'
            f'<p class="found" role="status"></p>{body}</div>')


def report_item(r):
    final = is_final(r[2])
    at = link(r[3])
    title = f'<a href="{esc(at[1])}">{esc(r[2])}</a>' if at else esc(r[2])
    return f'<li{" class=final" if final else ""}>{title} <span class="when">{esc(r[6])}</span></li>'


def reports(which):
    """Reports of one project, final report first and then newest first.

    which is the project name in technical-reports.csv, = and the title for a single report, or * for reports not shown elsewhere."""
    body = rows("technical-reports")[1:]
    shown = re.findall(r"\{\{reports:([^}*]+)\}\}", (ROOT / "pages" / "projects.html").read_text(encoding="utf-8"))

    def match(r, w):
        return r[2] == w[1:] if w.startswith("=") else name_of(r[4]) == w
    if which == "*":
        found = [r for r in body if not any(match(r, w) for w in shown)]
    else:
        found = [r for r in body if match(r, which)]
        if not found:
            warn(f"no reports found for '{which}' in pages/projects.html; check the project name in the reports spreadsheet")
            return ""
    found.sort(key=lambda r: not is_final(r[2]))
    items = [report_item(r) for r in found]
    if which == "*":
        return f'<ul class="reports">{"".join(items)}</ul>'
    head = 1 if is_final(found[0][2]) or len(items) == 1 else 0
    label = "Other reports from this project" if head else "Reports from this project"
    rest = f'<details><summary>{label}</summary><ul>{"".join(items[head:])}</ul></details>' if items[head:] else ""
    return f'<div class="reports">{"<ul>" + items[0] + "</ul>" if head else ""}{rest}</div>'


COURSES = json.loads((ROOT / "content" / "courses.json").read_text(encoding="utf-8"))


def courses():
    return '<div class="cards">' + "".join(
        f'<article class="card"><h3>{esc(c["title"])}</h3><p>{esc(c["about"])}</p><ul>{"".join(f"<li>{esc(t)}</li>" for t in c["topics"])}</ul>'
        f'<p>{esc(c["includes"])}. <span class="when">{esc(c["length"])}, {esc(c["date"])}</span></p><p><a class="btn" href="{esc(c["link"])}">View the course</a></p></article>' for c in COURSES) + "</div>"


# Recordings are grouped by the first subject whose words appear in the title
SUBJECTS = [("Operating Envelopes", r"operating envelope|export limits"), ("Electric Vehicles", r"\bEVs?\b|electric vehicle"),
            ("Solar PV and Hosting Capacity", r"hosting capacity|\bPV\b"), ("Smart Grids and Distribution System Operators", r"")]


def when(r):
    return datetime.strptime(r[5], "%d %b %Y" if r[5][0].isdigit() else "%b %Y")


def recorded():
    return [r for r in talks() if link(r[8])]


def talk_item(r):
    video_, slides = link(r[8]), link(r[7])
    title = f'<a href="{esc((video_ or slides)[1])}">{esc(r[2])}</a>'
    extra = (f' <a href="{esc(slides[1])}" aria-label="Slides: {esc(r[2])}">Slides</a>' if video_ and slides else "")
    where = f" on {esc(video_[0].replace('Resou Center', 'Resource Center'))}" if video_ and video_[0] != "Recording" else ""
    language = "" if r[6] == "English" else f", in {esc(r[6])}"
    return f'<li><span class="t">{title}</span> <span class="when">{esc(r[1])}, {esc(r[5])}{language}.</span> <span class="get">{"Video" + where + "." if video_ else "Slides."}{extra}</span></li>'


def recordings():
    left, out, jump = recorded(), [], []
    for name, words in SUBJECTS:
        found = [r for r in left if re.search(words, r[2], re.I)]
        left = [r for r in left if r not in found]
        if found:
            at = "webinars-" + re.sub(r"\W+", "-", name.lower())
            jump.append(f'<li><a href="courses-and-webinars.html#{at}">{esc(name)}</a></li>')
            out.append(f'<h3 id="{at}">{esc(name)}</h3><ul class="media">{"".join(map(talk_item, found))}</ul>')
    return f'<ul class="jump">{"".join(jump)}</ul>' + "".join(out)


def tutorials():
    found = [r for r in rows("invited-talks-webinars-and-tutorials")[1:] if "Tutorial" in r[3] and link(r[7])]
    return f'<ul class="media">{"".join(map(talk_item, found))}</ul>'


def quick():
    """The three buttons at the top of Home."""
    items = [("courses-and-webinars.html#courses", "Courses", "Hosting capacity, operating envelopes and advanced modelling"),
             ("courses-and-webinars.html#webinars", "Webinars", "By topic, from operating envelopes to electric vehicles"),
             ("technical-reports.html", "Reports", "By project, with the final report first")]
    return ('<nav class="quick" aria-label="Courses, webinars and reports">' + "".join(
        f'<a href="{u}"><strong>{t}</strong><span>{d}</span></a>' for u, t, d in items) + "</nav>")


HOME = json.loads((ROOT / "content" / "home.json").read_text(encoding="utf-8"))


def topics():
    """Home: courses, webinars and reports by topic, as chosen in content/home.json."""
    course = {c["title"]: c["link"] for c in COURSES}
    all_reports = rows("technical-reports")[1:]

    def block(name, items):
        return f'<h4>{name}</h4><ul>{"".join(items)}</ul>' if items else ""

    def report_li(r):
        project = name_of(r[4])
        note = "" if project.lower() in r[2].lower() else f"<small>{esc({'EDGE': 'Project EDGE'}.get(project, project))}</small>"
        return f'<li><a href="{esc(link(r[3])[1])}">{esc(r[2])}</a>{note}</li>'
    return '<div class="topics">' + "".join(
        f'<section><h3>{esc(t["title"])}</h3>'
        + block("Course", [f'<li><a href="{esc(course[c])}">{esc(c)}</a></li>' for c in t["courses"]])
        + block("Webinars", [f'<li><a href="{esc(link(r[8])[1])}">{esc(r[2])}</a></li>' for r in (pick(talks(), 8, w) for w in t["webinars"]) if r])
        + block("Reports", [report_li(r) for r in (pick(all_reports, 3, w) for w in t["reports"]) if r]) + "</section>" for t in HOME["topics"]) + "</div>"


def home_projects():
    """Home: the projects chosen in content/home.json, each with a link to its reports."""
    out = []
    for p in HOME["projects"]:
        r = next((r for r in rows("technical-reports")[1:] if name_of(r[4]) == p and link(r[4])), None)
        if not r:
            warn(f"the project '{p}' in content/home.json is no longer in the reports spreadsheet, so Home leaves it out")
            continue
        name = {"EDGE": "Project EDGE"}.get(p, p)
        out.append(f'<li><h3><a href="{esc(link(r[4])[1])}">{esc(name)}</a></h3><p>{esc(name_of(r[5]))}</p><p><a href="technical-reports.html#list-{slug(name)}" aria-label="Reports from {esc(name)}">Reports</a></p></li>')
    return f'<ul class="projects">{"".join(out)}</ul>'


GENERATED = {"courses": courses, "recordings": recordings, "tutorials": tutorials, "quick": quick, "topics": topics, "home-projects": home_projects}


def page(slug, preview=False, text_only=False):
    """The content of a page. text_only leaves out what is built from content/, for the search index."""
    s = (ROOT / "pages" / f"{slug}.html").read_text(encoding="utf-8")
    s = re.sub(r"\{\{list:([\w-]+)\}\}", lambda m: "" if text_only else listing(m[1]), s)
    s = re.sub(r"\{\{reports:([^}]+)\}\}", lambda m: "" if text_only else reports(m[1]), s)
    s = re.sub(r"\{\{(" + "|".join(GENERATED) + r")\}\}", lambda m: "" if text_only else GENERATED[m[1]](), s)

    def heading(m):
        title, photo = m[1], m[2]
        picture = f'<img src="img/{photo}" alt="">' if photo else ""
        return f'<header class="head{" photo" if photo else ""}"><h1>{title}</h1>{picture}</header>'
    return re.sub(r"\{\{heading:([^|}]+)(?:\|([^}]+))?\}\}", heading, s)


def menu(current):
    def link(s, t):
        return f'<a href="{s}.html"{" aria-current=page" if s == current else ""}>{esc(SHORT.get(s, t))}</a>'
    out = []
    for s, t, sub in MENU:
        if sub:
            on = current == s or current in dict(sub)
            opened = f'type="button" aria-expanded="{str(on).lower()}"'
            top = f'{link(s, t)}<button class="tog" {opened} aria-label="Show pages in {esc(t)}"></button>' if s else f'<button class="tog group" {opened}>{esc(t)}</button>'
            out.append(f'<li>{top}<ul{"" if on else " hidden"}>'
                       + "".join(f"<li>{link(*p)}</li>" for p in sub) + "</ul></li>")
        else:
            out.append(f"<li>{link(s, t)}</li>")
    return (f'<a class="skip" href="#content">Skip to main content</a>'
            f'<header class="site"><a class="name" href="index.html">Nando Ochoa<small>Professor of Smart Grids and Power Systems</small></a><button id="open" type="button" aria-expanded="false" aria-controls="menu">Menu</button>'
            f'<nav id="menu" aria-label="Main"><ul>{"".join(out)}</ul><button id="find" type="button">Search this site</button></nav></header>'
            '<dialog id="search" aria-label="Search this site"><form><input id="q" type="search" aria-label="Search this site" placeholder="Search this site" autocomplete="off"><button id="close" type="button">Close</button></form><p id="note" role="status"></p><ul class="hits" id="hits"></ul></dialog>')


def footer():
    return (f'<footer><p>{NAME}</p><ul>{"".join(f"<li><a href={chr(34)}{u}{chr(34)}>{t}</a></li>" for t, u in FOOTER)}</ul></footer>')


def index():
    """Search index: courses, papers, reports and talks, then one entry per paragraph or list item. l is a link to the item itself."""
    out = [{"u": "courses-and-webinars.html#courses", "p": "Course", "t": f'{c["title"]}. {c["about"]} {", ".join(c["topics"])}', "l": c["link"], "h": c["title"]} for c in COURSES]
    for name, label in [("technical-reports", "Technical report"), ("invited-talks-webinars-and-tutorials", "Talk"), ("journal-papers", "Journal paper"), ("conference-papers", "Conference paper")]:
        for x in entries(name):
            out.append({"u": f'{name}.html#list-{slug(x["g"])}', "p": "Webinar or recorded talk" if ("Video" in dict(x["more"])) else label,
                        "t": " ".join([x["t"] + ".", x["by"] + ".", x["at"] + ",", x["d"]] + ([x["g"]] if name == "technical-reports" else [])), "l": x["u"], "h": x["t"]})
    out.sort(key=lambda x: ["Course", "Webinar or recorded talk", "Technical report"].index(x["p"]) if x["p"] in ("Course", "Webinar or recorded talk", "Technical report") else 3)
    for page_, title in PAGES.items():
        body, anchor = page(page_, text_only=True), ""
        for m in re.finditer(r"<(h[23]|p|li)\b([^>]*)>(.*?)(?=</?(?:h[23]|p|li|ul|ol|section|div)\b)", body, flags=re.S):
            i = re.search(r'id="([^"]+)"', m[2])
            if i:
                anchor = "#" + i[1]
            text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m[3]))).strip()
            if len(text) > 3:
                out.append({"u": f"{page_}.html{anchor}", "p": title, "t": text})
    return out


FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lato:ital,wght@0,300;0,400;0,700;1,400;1,700&display=swap">')
DESC = "Prof Nando Ochoa, Professor of Smart Grids and Power Systems at The University of Melbourne. Electricity distribution networks, DER integration, and data-driven and AI techniques."


def new_tab(s):
    """Links that leave the website open in a new tab."""
    return re.sub(r'<a (?=[^>]*href="https?://)(?![^>]*href="' + re.escape(SITE) + ')', '<a target="_blank" rel="noopener" ', s)


def versioned(name):
    """The address of a style or script file, with a mark that changes when the file does, so browsers never mix old and new files."""
    return f"{name}?v={hashlib.sha256((ROOT / 'static' / name).read_bytes()).hexdigest()[:8]}"


def build():
    dist = ROOT / "dist"
    shutil.rmtree(dist, ignore_errors=True)
    shutil.copytree(ROOT / "static", dist)
    (dist / ".nojekyll").touch()
    (dist / "search-index.js").write_text("window.SITE_INDEX=" + json.dumps(index(), ensure_ascii=False), encoding="utf-8")
    for slug, title in PAGES.items():
        full = NAME if slug == "index" else f"{NAME} - {title}"
        (dist / f"{slug}.html").write_text(
            f'<!DOCTYPE html>\n<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(full)}</title>'
            f'<meta name="description" content="{DESC}"><link rel="canonical" href="{SITE}{"" if slug == "index" else slug + ".html"}"><meta property="og:title" content="{esc(full)}"><meta property="og:image" content="{SITE}img/home-2.jpg">'
            f'<link rel="icon" href="icon.svg">{FONTS}<link rel="stylesheet" href="{versioned("style.css")}"><link rel="stylesheet" href="{versioned("layout.css")}"></head><body>\n{menu(slug)}\n<main id="content" class="p-{slug}">\n{new_tab(page(slug))}\n</main>\n{new_tab(footer())}\n<script src="{versioned("site.js")}"></script></body></html>\n', encoding="utf-8")
    for old, new in MOVED.items():
        (dist / f"{old}.html").write_text(f'<!DOCTYPE html>\n<html lang="en-AU"><head><meta charset="utf-8"><title>{esc(PAGES[new])}</title><link rel="canonical" href="{SITE}{new}.html">'
                                          f'<meta http-equiv="refresh" content="0; url={new}.html"></head><body><p><a href="{new}.html">{esc(PAGES[new])}</a></p></body></html>\n', encoding="utf-8")
    print("Built", dist)


def data_uri(name):
    return f'data:image/{"png" if name.endswith("png") else "jpeg"};base64,' + base64.b64encode((ROOT / "static/img" / name).read_bytes()).decode()


def preview(target):
    """The whole site in one file: each page is a section, shown according to the address hash."""
    def local(s, slug):  # make heading ids unique across pages, and point links at them
        s = re.sub(r' id="([^"]+)"', lambda m: f' id="{slug}--{m[1]}"', s)
        return relink(s)

    def relink(s):
        return re.sub(r'href="([\w-]+)\.html(?:#([\w-]+))?"', lambda m: f'href="#{m[1]}{"--" + m[2] if m[2] else ""}"' if m[1] in PAGES else m[0], s)
    body = "".join(f'<div class="view p-{s}" id="{s}"{"" if s == "index" else " hidden"}>{local(page(s, True), s)}</div>' for s in PAGES)
    css = "".join((ROOT / "static" / f).read_text(encoding="utf-8") for f in ("style.css", "layout.css"))
    store = {n: data_uri(n) for n in sorted(set(re.findall(r'src="img/([^"]+)"', body)))}
    body = re.sub(r'src="img/([^"]+)"', r'data-img="\1"', body)
    idx = [{**x, "u": "#" + x["u"].replace(".html#", "--").replace(".html", "")} for x in index()]
    router = """{const IMG=%s;document.querySelectorAll('[data-img]').forEach(i=>i.src=IMG[i.dataset.img]);
const views=[...document.querySelectorAll('.view')],go=()=>{const el=document.getElementById(location.hash.slice(1));if(el&&el.id==='content')return;const v=el&&el.closest('.view')||views[0];
views.forEach(x=>x.hidden=x!==v);document.querySelectorAll('#menu li a').forEach(a=>{const on=a.getAttribute('href')==='#'+v.id;on?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current');
if(on){const li=a.parentElement,ul=li.parentElement.hidden?li.parentElement:li.querySelector('ul');if(ul){ul.hidden=false;ul.parentElement.querySelector('.tog').setAttribute('aria-expanded','true')}}});
el&&el!==v?el.scrollIntoView():scrollTo(0,0)};addEventListener('hashchange',go);go()}""" % json.dumps(store)
    desc = "Preview of a personal academic website on smart grids and electricity distribution networks, in teal and white with a side menu. Browse courses and webinars, research, projects, team, publications, research tools, talks, a brief CV and contact details, or search the site."
    Path(target).write_text(
        f'<!DOCTYPE html>\n<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nando Ochoa website</title><meta name="claude:search" content="{desc}">'
        f'{FONTS}<style>{css}</style></head><body>{relink(menu("index"))}<main id="content">{new_tab(body)}</main>{new_tab(footer())}<script>window.SITE_INDEX={json.dumps(idx, ensure_ascii=False).replace("</", "<" + chr(92) + "/")}</script>'
        f'<script>{(ROOT / "static/site.js").read_text(encoding="utf-8")}</script><script>{router}</script></body></html>', encoding="utf-8")
    print("Preview", target)


if __name__ == "__main__":
    build()
    if "--preview" in sys.argv:
        preview(sys.argv[sys.argv.index("--preview") + 1])
