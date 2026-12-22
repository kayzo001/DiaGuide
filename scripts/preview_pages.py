"""Build optional local page images. Requires pymupdf only at build time."""
import hashlib
import json
from pathlib import Path
import sys
from html import escape
import re
import unicodedata


def render(page, stem, clip=None):
    import pymupdf
    image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
    image.save(stem.with_suffix(".jpg"), jpg_quality=87)
    words = []
    for x, y, x2, y2, text, *_ in page.get_text("words", clip=clip):
        r = pymupdf.Rect(x, y, x2, y2) * page.rotation_matrix
        words.append([text, round(100*r.x0/page.rect.width, 3), round(100*r.y0/page.rect.height, 3),
                      round(100*r.width/page.rect.width, 3), round(100*r.height/page.rect.height, 3)])
    if clip and not words:
        raise ValueError(f"Empty passage {stem}")
    stem.with_suffix(".json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf8")


def clean(text):
    text = re.sub(r"(?m)^#{1,6}[ \t]+", "", text)
    text = re.sub(r"</?(?:mark|u|b|strong)>", "", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    return re.sub(r"\*\*([^*\n]+)\*\*", r"\1", text)


def compact(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text).replace("\xad", ""))


def reviewed_body(chunk):
    """Restrict NIDDK icon removal and table layout fixes to exact reviewed inputs."""
    text = chunk["texte"]
    if not re.search(r"[\ue000-\uf8ff]", text):
        return clean(text)
    review = json.loads(Path(__file__).with_name("niddk_preview_review.json").read_text(encoding="utf8"))
    meta = chunk["metadata"]
    doc = meta["doc_id"]
    source = review["sources"].get(doc)
    if (not source or meta["url"].replace("/alc-test", "/a1c-test") != source["url"]
            or source["passages"].get(chunk["chunk_id"]) != hashlib.sha256(text.encode()).hexdigest()):
        return None

    # NIDDK 9.40.0 .i-exit, .i-exit-nih and the previous/next navigation arrows.
    text = re.sub(r"\ue029 \*\*Previous:\*\* [^\n]* \*\*Next:\*\* \ue006", "", text)
    text = re.sub(r"\*\*Previous:\*\*\s+\*\*Next:\*\*\s+\ue029\s+\ue0065/6\s*$", "", text)
    text = re.sub(r"[ \t]*[\ue03a\ue03b]", "", text)
    if re.search(r"[\ue000-\uf8ff]", text):
        return None
    text = re.sub(r"<sup>\**(\d+)\**</sup>", r" [\1]", text)

    def table(match):
        rows = [[cell.replace("<br>", " ").replace("**", "").strip()
                 for cell in line[1:-1].split("|")] for line in match[0].splitlines()]
        if doc == "NIDDK_HYPO_EN":
            # The two source columns are independent lists. Keep the warning together.
            left, right = zip(*rows[2:])
            return ("\n".join([rows[0][0], *left]) + "\n\n" +
                    "\n".join([rows[0][1], *right[:3], " ".join(right[3:]).strip()]) + "\n")
        if doc == "NIDDK_TESTS_EN":
            # Column headings from the original NIDDK table, omitted at a page break.
            labels = ["Diagnosis", "A1C", "Fasting Plasma Glucose",
                      "Oral Glucose Tolerance Test*", "Random Plasma Glucose Test‡"]
            return "\n".join(f"{k} — {v}" for k, v in zip(labels, rows[0], strict=True)) + "\n"
        if doc == "NIDDK_A1C_EN":
            return "\n".join(" — ".join(row) for row in [rows[0], *rows[2:]]) + "\n"
        raise ValueError("Unreviewed table")

    text = re.sub(r"(?m)^(?:\|[^\n]*\|(?:\n|$))+", table, text)
    text = text.replace("- 2 hours after glucose intake", "* 2 hours after glucose intake")
    return clean(text.strip())


def local_pages(root, part=0, total=1):
    """One independent, clearly labelled PDF excerpt per corpus passage."""
    import pymupdf
    out = root / "previews" / "local"
    out.mkdir(parents=True, exist_ok=True)
    rows = (root / "chunks.jsonl").read_text(encoding="utf8").splitlines()
    for index, row in enumerate(rows, 1):
        if index % total != part:
            continue
        chunk = json.loads(row)
        meta = chunk["metadata"]
        key = [chunk["chunk_id"], meta["doc_id"], meta["titre"], meta["organisme"], meta["annee"], chunk["texte"]]
        stem = out / hashlib.sha256(json.dumps(key).encode()).hexdigest()
        if stem.with_suffix(".verified").is_file():
            continue
        body = reviewed_body(chunk)
        if body is None:
            print("Unsupported symbol", chunk["chunk_id"], flush=True)
            continue
        if body == chunk["texte"] and stem.with_suffix(".json").exists() and stem.with_suffix(".jpg").exists():
            words = json.loads(stem.with_suffix(".json").read_text(encoding="utf8"))
            if compact(body) == compact("".join(w[0] for w in words)):
                stem.with_suffix(".verified").touch()
                continue
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=595, height=842)
            page.draw_rect((0, 0, 595, 46), color=None, fill=(0, .36, .33))
            page.insert_text((34, 29), "DiaGuide    /    EXTRAIT LOCAL     ·     LOCAL EXCERPT",
                             fontsize=12, fontname="hebo", color=(1, 1, 1))
            title = escape(str(meta["titre"]))
            page.insert_htmlbox((34, 58, 561, 127),
                f'<b>{escape(str(meta["organisme"]))} · {escape(str(meta["annee"]))}</b><br>{title}',
                css="body {font: 15pt sans-serif; color: #103b40}")
            page.draw_line((34, 130), (561, 130), color=(.8, .87, .85))
            rect = pymupdf.Rect(34, 143, 561, 775)
            # Keep symbols, qualifiers and punctuation. Never interpret corpus markup as HTML.
            html = "<br>".join(escape(line) for line in body.splitlines())
            spare, scale = page.insert_htmlbox(rect, html, css=
                "body {font: 13pt sans-serif; line-height: 1.45; color: #18373f; overflow-wrap: anywhere}")
            if spare < 0:
                raise ValueError(chunk["chunk_id"])
            page.draw_line((34, 785), (561, 785), color=(.8, .87, .85))
            page.insert_text((34, 803), "Mise en page DiaGuide · Pagination locale uniquement / Reformatted by DiaGuide",
                             fontsize=10, color=(0, .36, .33))
            page.insert_text((34, 821), chunk["chunk_id"], fontsize=9)
            pdf.subset_fonts()
            pdf.save(stem.with_suffix(".pdf"), deflate=True, garbage=4)
        with pymupdf.open(stem.with_suffix(".pdf")) as doc:
            render(doc[0], stem, rect)
        words = json.loads(stem.with_suffix(".json").read_text(encoding="utf8"))
        if compact(body) == compact("".join(w[0] for w in words)):
            stem.with_suffix(".verified").touch()
        else:
            print("Mismatch", chunk["chunk_id"], flush=True)
        if index % 100 == 0:
            print(index, flush=True)
    print("Verified PDF excerpts", sum(1 for _ in out.glob("*.verified")), flush=True)


def main(folder):
    import pymupdf
    root = Path(__file__).resolve().parents[1] / "data/v3"
    entries = json.loads((root/"pages.json").read_text(encoding="utf8"))
    documents = {}
    for entry in entries.values():
        documents.setdefault((entry["doc"],entry["pdf"]),set()).update(p for _,_,p in entry["spans"])
    for (doc,digest),pages in sorted(documents.items()):
        path = folder/(doc+".pdf")
        if not path.is_file():
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Different PDF edition: "+doc)
        out = root/"previews"/digest
        out.mkdir(parents=True,exist_ok=True)
        with pymupdf.open(path) as pdf:
            for number in sorted(pages):
                page=pdf[number-1]
                render(page, out / str(number))
        print(doc,len(pages),flush=True)


if __name__=="__main__":
    if sys.argv[1] == "--local":
        local_pages(Path(__file__).resolve().parents[1] / "data/v3", *map(int, sys.argv[2:]))
    else:
        main(Path(sys.argv[1]))
