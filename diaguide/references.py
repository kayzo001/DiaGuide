"""Local evidence locations and edition history. No automatic replacement."""
import hashlib
import json
import re
from collections import defaultdict
from datetime import date
from functools import lru_cache
from . import config


def year(value):
    s = str(value).strip()
    return int(s) if re.fullmatch(r"(?:19|20)\d{2}", s) else None


def fingerprint(p):
    raw = json.dumps([p["metadata"], p["texte"]], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


@lru_cache(maxsize=2)
def page_index(path, stamp):
    return json.loads(path.read_text(encoding="utf8"))


def locate(p, quote="", start=None, end=None):
    m = p["metadata"]
    text = " ".join(p["texte"].split())
    quote = " ".join(quote.split())
    if quote and text.count(quote) == 1:
        start = text.index(quote)
        end = start + len(quote)
    elif quote:
        start,end = 0,0
    start = start or 0
    end = len(text) if end is None else end
    section = m.get("section", "").strip(" #*|")
    # Use explicit heading lines only, never arbitrary bold text inside a sentence.
    heads = [m[1].strip(" *") for m in re.finditer(
        r"(?m)^(?:#{1,6} +|\*\*)([^#\n]{3,110})[ \t]*$", p["texte"])
        if (m[0].startswith("#") or m[0].strip().endswith("**"))
        and len(" ".join(p["texte"][:m.end()].split())) <= start]
    if heads:
        section = heads[-1].strip()
    if section in ("", "Général", "General"):
        section = m.get("titre", "")
    section = section.replace("**","").replace("_","").strip(" *")
    path = config.CHUNKS_PATH.with_name("pages.json")
    entry = page_index(path, path.stat().st_mtime_ns).get(p["chunk_id"]) if path.exists() else None
    pages = []
    if (entry and entry["doc"] == m.get("doc_id") and entry["url"] == m.get("url")
            and entry["text"] == hashlib.sha256(text.encode()).hexdigest()):
        pages = sorted({n for a,b,n in entry["spans"] if min(end,b)-max(start,a) >= 35})
    elif type(m.get("page")) is int and m["page"] > 0:
        pages = [m["page"]]
    url = m.get("url", "")
    if pages and url.split("#")[0].lower().endswith(".pdf"):
        url = url.split("#")[0] + "#page=" + str(pages[0])
    label = " · ".join(x for x in (section, "PDF p. " + ", ".join(map(str,pages)) if pages else "",
                                    p["chunk_id"]) if x)
    return dict(section=section, pages=pages, locator=label, link=url)


def series(m):
    # A shared publisher alone does not identify a guideline series.
    name = m.get("series")
    if not name:
        title = m.get("titre", "").casefold()
        if re.search(r"\b(?:communiqué|press release)\b",title):
            name = m["doc_id"]
        else:
            # Matching titles can refer to distinct regional guidance.
            stem = re.sub(r"(?<!\d)(?:19|20)\d{2}(?!\d)", "", title)
            link = re.sub(r"(?<!\d)(?:19|20)\d{2}(?!\d)", "", m.get("url","").split("#")[0])
            name = (" ".join(re.findall(r"\w+",stem)) or m["doc_id"])+"|"+link
    return "|".join((m["organisme"], m.get("langue",""), name))


def distinct_editions(a,b):
    years = {year(m.get("annee")) for m in (a,b)}
    return None not in years and len(years)==2 and series(a)==series(b)


def chronology(a,b):
    x,y = year(a["year"]),year(b["year"])
    if not x or not y:
        return "Date à vérifier"
    if x == y:
        return "Même année"
    return f"{min(x,y)} → {max(x,y)} · vérifier la portée et le remplacement éventuel"


def editions(chunks):
    groups = defaultdict(list)
    for p in chunks:
        groups[p["metadata"]["doc_id"]].append(p)
    result = []
    for doc, items in groups.items():
        m = items[0]["metadata"]
        key = hashlib.sha256("".join(sorted(map(fingerprint,items))).encode()).hexdigest()
        result.append(dict(id=doc, key=key, series=series(m), title=m["titre"],
                           year=str(m["annee"]), url=m["url"], org=m["organisme"]))
    return result


def record(chunks):
    from . import graph
    graph.run("""UNWIND $rows AS x MATCH (d:Document {doc_id:x.id})
        MERGE (e:EditionGuide {key:x.key}) ON CREATE SET e += x, e.firstSeen=datetime()
        SET d.edition=x.key MERGE (d)-[:EDITION]->(e)""",rows=editions(chunks))


def assess(rows, today=None, age=5):
    current = (today or date.today()).year
    latest = defaultdict(int)
    for r in rows:
        n = year(r["year"])
        if n and n <= current:
            latest[r["series"]] = max(n, latest[r["series"]])
    for r in rows:
        n = year(r["year"])
        if not r["active"]:
            status = "Archive"
        elif not n or n > current:
            status = "Date à vérifier"
        elif latest[r["series"]] > n:
            status = "Édition plus récente repérée"
        elif current-n >= age:
            status = "Ancienneté à vérifier"
        else:
            status = "Surveillance"
        yield dict(r, status=status)


def register():
    from . import graph
    rows = graph.run("""MATCH (e:EditionGuide)
        RETURN e.id AS doc,e.title AS title,e.year AS year,e.org AS org,e.series AS series,
        e.key AS fingerprint,e.url AS url,toString(e.firstSeen) AS seen,
        EXISTS { MATCH (d:Document)-[:EDITION]->(e) WHERE d.edition=e.key } AS active
        ORDER BY series, year DESC, seen DESC""")
    from .watch import read
    history = read()
    for row in rows:
        log = [e for e in history.get(row["doc"],[]) if e["url"]==row["url"]]
        if log and row["active"]:
            row.update(web=log[-1]["status"],checked=log[-1]["checked"],observations=len(log),
                       detail=log[-1].get("error",""),dates=log[-1].get("dates",[]))
    return list(assess(rows))
