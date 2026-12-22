"""Optional publisher checks. Run once or weekly. No downloads enter the corpus."""
import argparse
import csv
import hashlib
from html.parser import HTMLParser
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import requests

from . import config, references, store

HOSTS = frozenset(("diabetes.org", "www.diabetes.org", "extranet.who.int", "has-sante.fr",
                   "www.has-sante.fr", "idf.org", "pmc.ncbi.nlm.nih.gov", "www.niddk.nih.gov",
                   "www.sante.gov.ma", "www.who.int"))
PATH = config.INDEX_DIR / "source-watch.json"


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = set()
        self.title = []
        self.inside = False

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "title":
            self.inside = True
        if tag == "meta" and (attr.get("property") or attr.get("name") or "").lower() in {
                "article:modified_time","article:published_time","citation_publication_date",
                "date","dcterms.modified","dc.date","last-modified"}:
            self.dates.update(re.findall(r"\b(?:19|20)\d{2}\b",attr.get("content") or ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.title.append(data)


def fetch(url):
    for _ in range(4):
        u = urlsplit(url)
        if u.scheme!="https" or u.netloc not in HOSTS:
            raise ValueError("Unapproved URL")
        with requests.get(url,stream=True,timeout=(5,15),allow_redirects=False,
                          headers={"User-Agent":"DiaGuide/1.0 (academic guideline monitor)"}) as r:
            if r.is_redirect:
                url = urljoin(url,r.headers["Location"])
                continue
            if r.status_code!=200:
                raise ValueError(f"HTTP {r.status_code}")
            data = bytearray()
            for part in r.iter_content(65536):
                data.extend(part)
                if len(data)>24*1024*1024:
                    raise ValueError("Document too large")
            if data.startswith(b"%PDF-"):
                return hashlib.sha256(data).hexdigest(), []
            if u.path.lower().endswith(".pdf") or "html" not in r.headers.get("Content-Type",""):
                raise ValueError("Unexpected format")
            meta = Metadata()
            meta.feed(data.decode("utf8","replace"))
            title = " ".join("".join(meta.title).split())
            if not title or re.search("captcha|access denied|just a moment|robot check",title,re.I):
                raise ValueError("Page unavailable")
            years = sorted(meta.dates.union(re.findall(r"\b(?:19|20)\d{2}\b",title)))
            return hashlib.sha256(json.dumps([title,years]).encode()).hexdigest(), years
    raise ValueError("Too many redirects")


def read():
    return json.loads(PATH.read_text(encoding="utf8")) if PATH.exists() else {}


def scan():
    history = read()
    removed = store.removed_docs()
    pages = config.CHUNKS_PATH.with_name("pages.json")
    pdf = {p["url"]:p["pdf"] for p in json.loads(pages.read_text()).values()} if pages.exists() else {}
    with config.INVENTORY_PATH.open(encoding="utf-8-sig") as f:
        docs = list(csv.DictReader(f,delimiter=";"))
    for row in docs:
        key,url = row["id"],row["url"]
        if key in removed:
            continue
        log = history.setdefault(key,[])
        item = dict(url=url,checked=datetime.now(timezone.utc).isoformat())
        try:
            digest,dates = fetch(url)
            old = next((r["digest"] for r in log if r["url"]==url and "digest" in r),None)
            baseline = pdf.get(url) or old
            changed = baseline and digest!=baseline
            newer = any(int(y)>(references.year(row["annee"]) or 9999) for y in dates)
            state = ("Modification à vérifier" if changed or newer else
                     "Repères stables" if baseline else "Premier relevé")
            item.update(digest=digest,dates=dates,status=state)
        except (ValueError,requests.RequestException) as exc:
            item.update(status="Vérification impossible", error=str(exc) if type(exc)==ValueError else type(exc).__name__)
        if log and all(log[-1].get(k)==item.get(k) for k in ("digest","url","status","error")):
            log[-1].update(checked=item["checked"])
        else:
            log.append(item)
        print(key,item["status"],flush=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(history,ensure_ascii=False),encoding="utf8")
    tmp.replace(PATH)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--weekly",action="store_true")
    weekly = parser.parse_args().weekly
    while True:
        scan()
        if not weekly:
            break
        time.sleep(7*86400)
