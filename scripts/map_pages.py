"""Index unambiguous text spans from local DOC_ID.pdf files (optional pypdf)."""
import hashlib
import json
import re
import sys
from pathlib import Path

from pypdf import PdfReader


def tokens(text):
    for m in re.finditer(r"\w+", text):
        yield m.group().casefold(), m.start(), m.end()


def spans(pages, text, width=12):
    # A sequence repeated on different pages cannot locate a citation.
    words = list(tokens(text))
    result = []
    for i in range(len(words)-width+1):
        page = pages.get(tuple(w for w, _, _ in words[i:i+width]))
        if not page:
            continue
        start, end = words[i][1], words[i+width-1][2]
        if result and page == result[-1][2] and start <= result[-1][1]:
            result[-1][1] = end
        else:
            result.append([start, end, page])
    return result


def extend(folder, chunks, index):
    for path in sorted(folder.glob("*.pdf")):
        docs = [c for c in chunks if c["metadata"]["doc_id"] == path.stem]
        if not docs:
            continue
        pages = {}
        for n, page in enumerate(PdfReader(path).pages, 1):
            words = [w for w, _, _ in tokens(page.extract_text())]
            for i in range(len(words)-11):
                key = tuple(words[i:i+12])
                if pages.setdefault(key, n) != n:
                    pages[key] = None
        fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
        count = 0
        for c in docs:
            text = " ".join(c["texte"].split())
            hits = spans(pages, text)
            if hits:
                count += 1
                index[c["chunk_id"]] = dict(doc=path.stem, url=c["metadata"]["url"],
                    pdf=fingerprint, text=hashlib.sha256(text.encode()).hexdigest(), spans=hits)
        print(path.stem, count, "/", len(docs), flush=True)
    return index


def main(folder):
    from diaguide import config, store
    index = extend(folder, store.load_chunks(), {})
    if not index:
        raise ValueError("No matching PDF passages")
    config.CHUNKS_PATH.with_name("pages.json").write_text(json.dumps(index, sort_keys=True), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
