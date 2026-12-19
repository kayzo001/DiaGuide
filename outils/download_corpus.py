#!/usr/bin/env python3
"""
DiaGuide - construction du corpus documentaire et du jeu de questions MedQuAD.

Usage :
    python download_corpus.py            # télécharge tout ce qui manque
    python download_corpus.py --force    # retélécharge tout

Entrée  : sources.csv (une ligne par document, métadonnées RG 25)
Sorties :
    corpus/raw/<id>.(html|pdf)     fichier original
    corpus/text/<id>.txt           texte principal nettoyé, en-tête de métadonnées
    corpus/metadata.jsonl          une ligne JSON par document (pour l'ingestion)
    corpus/report.txt              ce qui a réussi / échoué
    testset/medquad_niddk_diabetes.csv   questions-réponses NIDDK sur le diabète

Uniquement la bibliothèque standard ; utilise bs4 / pypdf s'ils sont installés.
"""
import csv, hashlib, io, json, os, re, sys, time, urllib.request, zipfile
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "corpus", "raw")
TXT = os.path.join(ROOT, "corpus", "text")
TEST = os.path.join(ROOT, "testset")
UA = "Mozilla/5.0 (DiaGuide academic project; corpus builder)"
MEDQUAD_ZIP = "https://github.com/abachaa/MedQuAD/archive/refs/heads/master.zip"
DIAB_WORDS = re.compile(r"diabet|hypoglyc|hyperglyc|insulin|glucose|ketoacid|a1c|metformin", re.I)


try:  # utilise les certificats de Windows (corrige CERTIFICATE_VERIFY_FAILED avec un antivirus)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass


def fetch_curl(url):
    """Repli : curl (sous Windows, curl.exe utilise le magasin de certificats du système)."""
    import subprocess, tempfile
    exe = "curl.exe" if os.name == "nt" else "curl"
    with tempfile.TemporaryDirectory() as d:
        out, hdr, jar = (os.path.join(d, n) for n in ("body", "headers", "cookies"))
        cmd = [exe, "-L", "-s", "-S", "--fail", "--max-redirs", "20", "--max-time", "90",
               "-c", jar, "-b", jar, "-A", UA, "-D", hdr, "-o", out, url]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"curl: {p.stderr.strip()[:200]}")
        with open(hdr, encoding="latin-1") as f:
            ctypes = re.findall(r"(?im)^content-type:\s*(.+)$", f.read())
        with open(out, "rb") as f:
            return f.read(), (ctypes[-1].strip() if ctypes else "")


def fetch(url, retries=1):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except Exception as e:  # noqa
            last = e
            if "CERTIFICATE" in str(e) or "redirect" in str(e).lower():
                break  # inutile de réessayer : passer directement à curl
            time.sleep(2 * (i + 1))
    try:
        return fetch_curl(url)
    except Exception as e2:  # noqa
        raise RuntimeError(f"{last} | {e2}")


# ---------- extraction du texte principal (HTML) ----------
SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form",
        "button", "svg", "iframe", "select", "figure"}
BLOCK = {"p", "div", "section", "article", "li", "ul", "ol", "h1", "h2", "h3", "h4",
         "h5", "h6", "tr", "table", "br", "dd", "dt", "blockquote", "main"}


class MainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.in_main = 0
        self.main_parts, self.all_parts = [], []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        if tag in ("main", "article"):
            self.in_main += 1
        if tag in BLOCK:
            self._emit("\n")
        if tag in ("h1", "h2", "h3", "h4") and not self.skip:
            self._emit("## " if tag != "h1" else "# ")
        if tag == "li" and not self.skip:
            self._emit("- ")

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag in ("main", "article") and self.in_main:
            self.in_main -= 1
        if tag in BLOCK:
            self._emit("\n")

    def handle_data(self, data):
        if not self.skip:
            self._emit(data)

    def _emit(self, s):
        self.all_parts.append(s)
        if self.in_main:
            self.main_parts.append(s)


JUNK_LINES = re.compile(
    r"^(skip to main content|on this page:?|share|print|email|related|back to top|"
    r"official websites use \.gov|an official website of the united states government|"
    r"passer au contenu principal|partager.*|imprimer|lire la suite|en savoir plus|"
    r"clinical trials for .*|image|photo|credits?|©)$", re.I)


def clean_text(t):
    t = t.replace("\xa0", " ").replace("​", "")
    lines, seen = [], set()
    for ln in t.splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if not ln or ln in ("#", "##", "-"):
            lines.append("")
            continue
        if JUNK_LINES.match(ln):
            continue
        key = ln.lower()
        if len(ln) > 120 and key in seen:  # paragraphe long répété (encadrés)
            continue
        seen.add(key)
        lines.append(ln)
    t = "\n".join(lines)
    t = re.sub(r"\n(- |## |# )\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def html_to_text(raw):
    html = raw.decode("utf-8", errors="replace")
    try:  # bs4 si disponible : plus robuste
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(list(SKIP)):
            tag.decompose()
        node = soup.find("main") or soup.find("article") or soup.body or soup
        # les balises en ligne (liens, gras...) ne doivent pas couper les phrases
        for t in node.find_all(["a", "span", "strong", "em", "b", "i", "sup", "sub", "abbr", "small", "u"]):
            t.unwrap()
        soup.smooth()
        for h in node.find_all(["h1", "h2", "h3", "h4"]):
            h.insert_before("\n## ")
        for li in node.find_all("li"):
            li.insert_before("\n- ")
        return clean_text(node.get_text("\n"))
    except ImportError:
        p = MainText()
        p.feed(html)
        text = "".join(p.main_parts) if len("".join(p.main_parts).strip()) > 500 else "".join(p.all_parts)
        return clean_text(text)


def pdf_to_text(path):
    try:
        from pypdf import PdfReader
        r = PdfReader(path)
        return clean_text("\n\n".join((pg.extract_text() or "") for pg in r.pages))
    except ImportError:
        pass
    if os.system("pdftotext -v >/dev/null 2>&1") == 0:
        out = path + ".txt"
        os.system(f'pdftotext -layout "{path}" "{out}"')
        if os.path.exists(out):
            with open(out, encoding="utf-8", errors="replace") as f:
                t = f.read()
            os.remove(out)
            return clean_text(t)
    return ""


BREAD = {"home", "health information", "diabetes", "diabetes overview", "preventing diabetes problems",
         "english", "español", "view or print all sections", "on this page:", "living with diabetes"}
FOOTER = re.compile(r"^(clinical trials.*|what are clinical trials.*|watch a video of niddk director.*|"
                    r"what clinical studies .*|the niddk conducts and supports clinical trials.*|references|last reviewed .*|share this page|give today.*|"
                    r"article information|footnotes|related links|learn what to do|"
                    r"add diabetes\.org as a preferred source.*)$", re.I)
PMC_NOISE = re.compile(r"^(\. 20\d\d .*doi:.*|collection date .*|© 20\d\d by the american diabetes association|"
                       r"readers may use this work.*|pmc copyright notice|pmcid: .*|"
                       r"american diabetes association professional practice committee.*)$", re.I)


def site_cleanup(text, org):
    """NIDDK / ADA / PMC : fil d'Ariane, sommaire, pied de page, bibliographie."""
    if org not in ("NIDDK", "ADA"):
        return text
    lines = [l for l in text.split("\n")
             if l.strip().lower() not in BREAD and not PMC_NOISE.match(l.strip())]
    stripped = [l.strip() for l in lines]
    # sommaire en haut de page : lignes courtes qui reviennent plus loin comme titres
    lines = [l for k, l in enumerate(lines)
             if not (k < 40 and l.strip() and len(l.strip()) < 90 and l.strip() in stripped[k + 1:])]
    for j, l in enumerate(lines):
        if j > 20 and FOOTER.match(l.strip()):
            lines = lines[:j]
            break
    text = "\n".join(lines)
    text = re.sub(r"(?<=[a-z,;(])\n(?=[a-z(])", " ", text)  # phrases coupées
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def header(row, n_chars):
    keys = ["id", "organisme", "titre", "annee", "langue", "url", "licence"]
    lines = ["---"] + [f"{k}: {row.get(k, '')}" for k in keys] + [
        f"date_telechargement: {time.strftime('%Y-%m-%d')}", f"caracteres: {n_chars}", "---", ""]
    return "\n".join(lines)


def build_corpus(force=False):
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(TXT, exist_ok=True)
    with open(os.path.join(ROOT, "sources.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    report, meta, hashes = [], [], {}
    for row in rows:
        sid, url = row["id"], row["url"]
        if row["type"] == "manuel":
            stale = os.path.join(TXT, f"{sid}.txt")
            if os.path.exists(stale):
                os.remove(stale)  # ancienne page sans contenu
            report.append(f"MANUEL {sid}: à télécharger à la main (formulaire) : {url}")
            print(report[-1])
            continue
        ext = "pdf" if row["type"] == "pdf" else "html"
        raw_path = os.path.join(RAW, f"{sid}.{ext}")
        txt_path = os.path.join(TXT, f"{sid}.txt")
        try:
            if row["type"] == "lien_pdf":
                # page web qui renvoie vers un PDF : url#motcle -> premier lien .pdf contenant motcle
                pdf_path = os.path.join(RAW, f"{sid}.pdf")
                page_url, _, kw = url.partition("#")
                if os.path.exists(pdf_path) and not force:
                    ext, raw_path = "pdf", pdf_path
                else:
                    page, _ = fetch(page_url)
                    from urllib.parse import urljoin
                    links = [urljoin(page_url, h) for h in re.findall(r'href="([^"]+?\.pdf[^"]*)"',
                                                                         page.decode("utf-8", "replace"), re.I)]
                    links = [l for l in links if kw.lower() in l.lower()] or links
                    if links:
                        url, ext, raw_path = links[0], "pdf", pdf_path
                        report.append(f"INFO  {sid}: PDF trouvé sur la page -> {url}")
                        print(report[-1])
                    else:
                        url, ext = page_url, "html"
                        with open(raw_path, "wb") as f:
                            f.write(page)
            if force or not os.path.exists(raw_path):
                data, ctype = fetch(url)
                if "pdf" in ctype.lower() and ext != "pdf":
                    ext, raw_path = "pdf", os.path.join(RAW, f"{sid}.pdf")
                with open(raw_path, "wb") as f:
                    f.write(data)
                time.sleep(1)  # politesse envers les serveurs
            with open(raw_path, "rb") as f:
                data = f.read()
            text = pdf_to_text(raw_path) if ext == "pdf" else html_to_text(data)
            text = site_cleanup(text, row["organisme"])
            if len(text) < 300:
                report.append(f"WARN  {sid}: texte trop court ({len(text)} car.) - vérifier à la main : {url}")
            h = hashlib.md5(text.encode()).hexdigest()
            if h in hashes:
                report.append(f"DUP   {sid}: identique à {hashes[h]} - ignoré")
                continue
            hashes[h] = sid
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(header(row, len(text)) + text + "\n")
            meta.append({**{k: row[k] for k in row}, "fichier": f"text/{sid}.txt", "caracteres": len(text)})
            report.append(f"OK    {sid}: {len(text)} caractères")
        except Exception as e:  # noqa
            report.append(f"FAIL  {sid}: {e} - télécharger à la main : {url}")
        print(report[-1])
    # documents ajoutés à la main dans corpus/text (ex. nettoyés depuis les pages fournies)
    known = {m["id"] for m in meta}
    for fn in sorted(os.listdir(TXT)):
        sid = fn[:-4]
        if fn.endswith(".txt") and sid not in known:
            with open(os.path.join(TXT, fn), encoding="utf-8") as f:
                parts = f.read().split("---")
            head = parts[1] if len(parts) > 2 else ""
            m = dict(re.findall(r"^(\w+): (.*)$", head, re.M))
            m["fichier"] = f"text/{fn}"
            meta.append(m)
            report.append(f"LOCAL {sid}: document déjà présent, ajouté aux métadonnées")
    with open(os.path.join(ROOT, "corpus", "metadata.jsonl"), "w", encoding="utf-8") as f:
        for m in meta:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    with open(os.path.join(ROOT, "corpus", "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")


# ---------- MedQuAD : questions NIDDK sur le diabète ----------
def build_medquad(force=False):
    os.makedirs(TEST, exist_ok=True)
    out = os.path.join(TEST, "medquad_niddk_diabetes.csv")
    if os.path.exists(out) and not force:
        print("MedQuAD déjà extrait")
        return
    zpath = os.path.join(ROOT, "corpus", "raw", "MedQuAD-master.zip")
    if force or not os.path.exists(zpath):
        print("Téléchargement de MedQuAD...")
        data, _ = fetch(MEDQUAD_ZIP)
        with open(zpath, "wb") as f:
            f.write(data)
    import xml.etree.ElementTree as ET
    rows = []
    with zipfile.ZipFile(zpath) as z:
        for name in z.namelist():
            if "NIDDK" not in name or not name.endswith(".xml"):
                continue
            try:
                root = ET.fromstring(z.read(name))
            except ET.ParseError:
                continue
            focus = (root.findtext("Focus") or "").strip()
            url = root.get("url", "")
            for qa in root.iter("QAPair"):
                q = qa.find("Question")
                a = (qa.findtext("Answer") or "").strip()
                qt = (q.text or "").strip() if q is not None else ""
                if not a or not DIAB_WORDS.search(focus + " " + qt):
                    continue
                rows.append({
                    "id": f"MQ{len(rows) + 1:04d}",
                    "langue": "en",
                    "categorie": "simple",
                    "question": qt,
                    "reponse_reference": re.sub(r"\s+", " ", a),
                    "type_question": q.get("qtype", "") if q is not None else "",
                    "focus": focus,
                    "source_url": url,
                })
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)
    print(f"MedQuAD : {len(rows)} questions diabète extraites -> {out}")


if __name__ == "__main__":
    force = "--force" in sys.argv
    build_corpus(force)
    try:
        build_medquad(force)
    except Exception as e:  # noqa
        print(f"FAIL  MedQuAD: {e} - télécharger le ZIP à la main : {MEDQUAD_ZIP}")
