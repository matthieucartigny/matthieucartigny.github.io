"""Add new journal papers from ORCID to publications.html.

Runs weekly on GitHub (see .github/workflows/update-publications.yml).
Papers already on the page are left exactly as they are. Any ORCID journal
article whose title is not yet on the page is added at the top of the
journal list, between the AUTO-PUBLICATIONS markers, in the page's own style.
Author lists, journal, volume and pages come from Crossref via the DOI.
"""
import html
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ORCID_ID = "0000-0001-6446-5577"
MY_FAMILY_NAME = "Cartigny"
# Only papers from this year onwards are added automatically, so older papers
# missing from the hand-made list don't suddenly appear at the top. Lower it to include them.
MIN_YEAR = 2025
ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "publications.html"
STUDENTS = ROOT / "scripts" / "students.txt"
LINKS = ROOT / "scripts" / "publication_links.json"
START = "<!-- AUTO-PUBLICATIONS START -->"
END = "<!-- AUTO-PUBLICATIONS END -->"
UA = "publications-page-updater (https://matthieucartigny.github.io)"


def get_json(url, accept="application/json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def norm(text):
    """Lower-case letters and digits only, for title matching."""
    text = unicodedata.normalize("NFKD", html.unescape(text))
    return re.sub(r"[^a-z0-9]", "", text.lower())


def orcid_works():
    data = get_json(f"https://pub.orcid.org/v3.0/{ORCID_ID}/works")
    works = []
    for group in data.get("group", []):
        summ = (group.get("work-summary") or [{}])[0]
        if summ.get("type") != "journal-article":
            continue
        doi = None
        for eid in (group.get("external-ids") or {}).get("external-id", []):
            if eid.get("external-id-type") == "doi":
                doi = eid.get("external-id-value", "").strip().lower()
                doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)
                break
        title = (((summ.get("title") or {}).get("title")) or {}).get("value", "")
        year = ((((summ.get("publication-date") or {}).get("year")) or {}).get("value"))
        journal = ((summ.get("journal-title") or {}).get("value")) or ""
        url = ((summ.get("url") or {}).get("value")) or ""
        if title:
            works.append({"doi": doi, "title": title.strip(), "year": year,
                          "journal": journal.strip(), "url": url})
    return works


def initials(given):
    parts = re.split(r"[\s\-\.]+", given or "")
    return "".join(p[0].upper() + "." for p in parts if p)


def crossref(doi):
    try:
        m = get_json("https://api.crossref.org/works/" + urllib.parse.quote(doi))["message"]
    except Exception as e:  # noqa: BLE001
        print(f"  Crossref lookup failed for {doi}: {e}")
        return None
    authors = []
    for a in m.get("author", []):
        if "family" in a:
            authors.append((a["family"], initials(a.get("given", ""))))
        elif "name" in a:
            authors.append((a["name"], ""))
    date = (m.get("published") or m.get("issued") or {}).get("date-parts", [[None]])[0]
    return {
        "title": (m.get("title") or [""])[0],
        "authors": authors,
        "journal": (m.get("container-title") or [""])[0],
        "volume": m.get("volume", ""),
        "issue": m.get("issue", ""),
        "page": m.get("page", ""),
        "article": m.get("article-number", ""),
        "year": str(date[0]) if date and date[0] else None,
    }


def load_students():
    out = []
    if STUDENTS.exists():
        for line in STUDENTS.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "," in line:
                fam, ini = [x.strip() for x in line.split(",", 1)]
                out.append((norm(fam), ini[:1].upper()))
    return out


def author_html(authors, students):
    bits = []
    for fam, ini in authors:
        text = html.escape(f"{fam}, {ini}" if ini else fam)
        if fam.lower() == MY_FAMILY_NAME.lower():
            text = f'<font color="white"><b> {text}</b></font>'
        elif (norm(fam), ini[:1]) in students:
            text = f"<u>{text}</u>"
        bits.append(text)
    if len(bits) > 1:
        return ", ".join(bits[:-1]) + " and " + bits[-1]
    return bits[0] if bits else ""


def journal_html(c):
    s = f"<i> {html.escape(c['journal'])} </i>"
    vol = c["volume"] + (f"({c['issue']})" if c["issue"] else "")
    if vol:
        s += f", {html.escape(vol)}"
    if c["page"]:
        s += f", pp.{html.escape(c['page'])}" if "-" in c["page"] else f", p.{html.escape(c['page'])}"
    elif c["article"]:
        s += f", p.{html.escape(c['article'])}"
    return s


def entry_html(title, authors, journal, links):
    link_html = "  &nbsp &nbsp \n\t\t\t\t".join(
        f'<a href="{html.escape(u, quote=True)}">{html.escape(t)}</a>' for t, u in links)
    return f"""
\t\t\t<font color="white">
\t\t\t\t{html.escape(title)}
\t\t\t</font>
\t\t\t<br>
\t\t\t<font size="-1">
\t\t\t\t{authors}
\t\t\t\t<br>
\t\t\t\t{journal}
\t\t\t\t<span style="float:right;">
\t\t\t\t{link_html}  &nbsp &nbsp
\t\t\t\t</span>
\t\t\t</font>
\t\t\t<br>
\t\t\t<br>"""


def main():
    page = PAGE.read_text(encoding="utf-8")
    if START not in page or END not in page:
        sys.exit("Markers not found in publications.html")
    before, rest = page.split(START, 1)
    _, after = rest.split(END, 1)
    existing = norm(re.sub(r"<[^>]+>", " ", before + after))

    works = orcid_works()  # if ORCID can't be reached, this fails and nothing changes
    print(f"ORCID lists {len(works)} journal articles")
    students = load_students()
    extra = {k.lower(): v for k, v in json.loads(LINKS.read_text(encoding="utf-8")).items()
             if not k.startswith("_")} if LINKS.exists() else {}

    new, seen = [], set()
    for w in works:
        key = norm(w["title"])
        if not key or key in seen or key[:80] in existing:
            continue
        seen.add(key)
        c = crossref(w["doi"]) if w["doi"] else None
        if c and c["authors"]:
            authors = author_html(c["authors"], students)
            journal = journal_html(c)
            year = c["year"] or w["year"]
        else:
            authors = ""
            journal = f"<i> {html.escape(w['journal'])} </i>" if w["journal"] else ""
            year = w["year"]
        links = []
        if w["doi"]:
            links.append(("journal", "https://doi.org/" + w["doi"]))
        elif w["url"]:
            links.append(("link", w["url"]))
        for item in extra.get(w["doi"] or "", []):
            links.append((item["text"], item["url"]))
        if not year or int(year) < MIN_YEAR:
            continue
        new.append((year, w["title"], authors, journal, links))
        print(f"  adding: {year} {w['title'][:70]}")

    new.sort(key=lambda e: e[0], reverse=True)
    block, current_year = "", None
    for year, title, authors, journal, links in new:
        if year != current_year:
            block += f"\n\t\t\t<br>{year}\n\t\t\t<br>\n\t\t\t<br>\n\t\t\t<br>"
            current_year = year
        block += entry_html(title, authors, journal, links)
    if block:
        block += "\n\t\t\t<br>\n\t\t\t"

    updated = before + START + block + END + after
    if updated != page:
        PAGE.write_text(updated, encoding="utf-8")
        print(f"publications.html updated ({len(new)} automatically added papers)")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
