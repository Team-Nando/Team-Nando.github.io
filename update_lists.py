#!/usr/bin/env python3
"""Copies the four Google Sheets into content/*.csv, using only the Python standard library.

    python update_lists.py            download the sheets and update the lists
    python update_lists.py FOLDER     read FOLDER/<list>.xlsx instead of downloading

A sheet that can't be read, or that doesn't look right, is left out: its last good list stays in place.
The exit code is 0 if all four lists are fine and 3 if at least one was left out.
"""
import csv, io, re, sys, time, urllib.request, zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

CONTENT = Path(__file__).parent / "content"
# list: (Google Sheet, column names, number of the date column or None)
SHEETS = {
    "journal-papers": ("1wLimTNLmJerXJSDAlOWnPuvW1JPYiqBrcTTmNDtkYTM", ["Authors", "Title", "Journal", "Publication Info", "Links"], None),
    "conference-papers": ("1PzTwFtbDl_B9hovr04P9_-XCdGy_R7bTu9LL-AAbaRM", ["Authors", "Title", "Conference", "Presented", "Links"], None),
    "technical-reports": ("1YwfolUy49q06FebNQJ0Ny6asmz3cDMZHSo3KhYQVcXQ", ["Authors", "Title", "Link", "Project (Website)", "Company/Funder", "Date"], 6),
    "invited-talks-webinars-and-tutorials": ("12zHFwhZULAkIBtv4DfH0oypS6FV2DkLjBVVCgkxt2SA",
                                             ["Organization(s)", "Title", "Type", "City, Country", "Date", "Language", "Slides", "Video"], 5),
}
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def sheet_url(name):
    return f"https://docs.google.com/spreadsheets/d/{SHEETS[name][0]}/edit"


def download(name):
    url = f"https://docs.google.com/spreadsheets/d/{SHEETS[name][0]}/export?format=xlsx"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError as e:
            error = e
            time.sleep(5 * (attempt + 1))
    raise ValueError(f"could not download the sheet ({error})")


def column(ref):
    n = 0
    for c in re.match(r"[A-Z]+", ref)[0]:
        n = n * 26 + ord(c) - 64
    return n - 1


def read(data, date_column):
    """The first tab of an .xlsx file as rows of text, with links written as [label](address)."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        book = ElementTree.fromstring(z.read("xl/workbook.xml"))
        targets = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(P + "Relationship")}
        path = "xl/" + targets[book.find(f"{S}sheets/{S}sheet").get(R + "id")].removeprefix("/xl/")
        sheet = ElementTree.fromstring(z.read(path))
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(t.text or "" for t in si.iter(S + "t")) for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall(S + "si")]
        rels = path.replace("worksheets/", "worksheets/_rels/") + ".rels"
        address = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read(rels)).iter(P + "Relationship")} if rels in z.namelist() else {}
    except (zipfile.BadZipFile, KeyError, AttributeError, ElementTree.ParseError) as e:
        raise ValueError(f"the download is not a spreadsheet ({type(e).__name__})")
    links = {}
    for h in sheet.iter(S + "hyperlink"):  # one link can cover several cells, as in E26:E29
        first, last = (h.get("ref").split(":") * 2)[:2]
        for row in range(int(re.sub(r"\D", "", first)), int(re.sub(r"\D", "", last)) + 1):
            for col in range(column(first), column(last) + 1):
                links[row, col] = address.get(h.get(R + "id"), "")
    out, copied = [], {}  # copied: formulas filled down a column, which the file spells out only once
    for row in sheet.iter(S + "row"):
        cells = {}
        for c in row.findall(S + "c"):
            ref, kind, v = c.get("r"), c.get("t"), c.findtext(S + "v") or ""
            url = links.get((int(re.sub(r"\D", "", ref)), column(ref)), "")
            if kind == "s":
                v = shared[int(v)]
            elif kind == "inlineStr":
                v = "".join(t.text or "" for t in c.iter(S + "t"))
            elif v and kind in (None, "n"):
                number = float(v)
                if column(ref) == date_column and out:
                    d = date(1899, 12, 30) + timedelta(days=int(number))
                    v = f"{d.day} {d:%b %Y}"
                else:
                    v = str(int(number)) if number == int(number) else v
            f = c.find(S + "f")
            text = (f.text or "") if f is not None else ""
            if f is not None and f.get("t") == "shared":
                text = copied.setdefault(f.get("si"), text)
            formula = re.match(r'HYPERLINK\("([^"]*)"\s*[,;]\s*"((?:[^"]|"")*)"\)', text)
            if formula:
                url, v = formula[1], formula[2].replace('""', '"')
            v = re.sub(r"\s+", " ", v).strip()
            if url.startswith(("http://", "https://")):
                url = url.strip().replace(" ", "%20")
                v = f"[{re.sub(r'[][]', '', v) or 'Link'}]({url})"
            cells[column(ref)] = v
        out.append([cells.get(i, "") for i in range(max(cells, default=-1) + 1)])
    return out


def check(name, rows, old):
    """The rows to keep, or a ValueError that says what is wrong with the sheet."""
    _, names, date_column = SHEETS[name]
    if not rows or rows[0][1:len(names) + 1] != names:
        raise ValueError(f"the column names changed; expected {', '.join(names)}")
    width = len(old[0])
    if any(any(r[width:]) for r in rows[1:]):
        raise ValueError("there is a new column at the right")
    rows = [(r + [""] * width)[:width] for r in rows if len(r) > 2 and r[2]]  # a row without a title is not ready yet
    if len(rows) - 1 < 0.9 * (len(old) - 1):
        raise ValueError(f"it has {len(rows) - 1} rows, against {len(old) - 1} before")
    rows[0] = old[0]
    numbers = [r[0] for r in rows[1:] if r[0]]
    twice = {n for n in numbers if numbers.count(n) > 1}
    if twice:
        raise ValueError(f"item number {', '.join(sorted(twice))} is used more than once")
    for r in rows[1:]:
        item = f"item {r[0] or r[2]!r}"
        if date_column is not None:
            try:
                datetime.strptime(r[date_column], "%d %b %Y")
            except ValueError:
                raise ValueError(f"{item}: the date {r[date_column]!r} was not understood")
    return rows


def update(folder=None):
    problems = []
    for name, (_, _, date_column) in SHEETS.items():
        target = CONTENT / f"{name}.csv"
        with open(target, encoding="utf-8", newline="") as f:
            old = list(csv.reader(f))
        try:
            data = (Path(folder) / f"{name}.xlsx").read_bytes() if folder else download(name)
            new = check(name, read(data, date_column), old)
        except (ValueError, IndexError, OSError) as e:
            problems.append(name)
            print(f"::warning title=List not updated::{name}: {e}. The site keeps the last good list. Sheet: {sheet_url(name)}")
            continue
        if new != old:
            with open(target, "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(new)
        print(f"{name}: {'updated' if new != old else 'no changes'}")
    return problems


if __name__ == "__main__":
    sys.exit(3 if update(*sys.argv[1:2]) else 0)
