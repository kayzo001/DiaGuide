"""Only serve indexed PDF pages from the current local corpus."""
from base64 import b64encode
from difflib import SequenceMatcher
import json
import re
import secrets
import hmac
import hashlib

from . import config, references, store

_key = secrets.token_bytes(32)


def signature(chunk_id, excerpt, kind="original"):
    return hmac.digest(_key, json.dumps([chunk_id, excerpt, kind]).encode(), "sha256").hex()


def local_stem(chunk):
    meta = chunk["metadata"]
    key = [chunk["chunk_id"], meta["doc_id"], meta["titre"], meta["organisme"], meta["annee"], chunk["texte"]]
    return config.CHUNKS_PATH.parent / "previews" / "local" / hashlib.sha256(json.dumps(key).encode()).hexdigest()


def matches(passage, excerpt):
    if not passage or not isinstance(excerpt, str) or not 12 <= len(excerpt) <= 5000:
        return False
    text = " ".join(passage["texte"].split())
    quote = " ".join(excerpt.strip("…").split())
    if len(quote) < 12:
        return False
    if quote in text:
        return True
    # Multiple verbatim sentences may have been cited from one passage.
    parts = [" ".join(part.split()) for part in excerpt.split("\n\n")]
    return all(len(part) >= 12 and part in text for part in parts)


def available(stem):
    if stem.parent.name == "local" and not stem.with_suffix(".verified").is_file():
        return False
    return all(stem.with_suffix(ext).is_file() for ext in (".jpg", ".json"))


def original_root(chunk_id):
    path = config.CHUNKS_PATH.with_name("pages.json")
    if not path.is_file():
        return None
    entry = references.page_index(path, path.stat().st_mtime_ns).get(chunk_id)
    if entry and re.fullmatch("[a-f0-9]{64}", entry.get("pdf", "")):
        return path.parent / "previews" / entry["pdf"]
    return None


def offer(source):
    quote, cid = source.get("extrait"), source.get("chunk_id")
    if not cid or not quote or "réservé" in quote.casefold() or "reserved for medical review" in quote.casefold():
        return source
    passage = store.get_kb().by_id.get(cid)
    if not matches(passage, quote):
        return source
    if source.get("pages"):
        root = original_root(cid)
        located = references.locate(passage, quote=quote.strip("…"))["pages"]
        pages = [n for n in source["pages"] if n in located and root and available(root / str(n))]
        if pages:
            return dict(source, preview_key=signature(cid, quote), preview_pages=pages)
    if available(local_stem(passage)):
        return dict(source, preview_key=signature(cid, quote, "local"), local_preview=True)
    return source


def attach_previews(answer):
    if not isinstance(answer, dict) or answer.get("status") != "answered" or answer.get("alert") or answer.get("comparison") or not answer.get("sources"):
        return answer
    return dict(answer, sources=[offer(source) for source in answer["sources"]])


def tokens(text):
    return re.findall(r"\w+",text.casefold())


def highlights(words,quote):
    # Do not highlight fuzzy matches, short labels or repeated page headers.
    page=[]
    for index,word in enumerate(words):
        page.extend((token,index) for token in tokens(word[0]))
    content=[word for word,_ in page]
    needle=tokens(quote)
    selected=set()
    for start,_,length in SequenceMatcher(None,content,needle,autojunk=False).get_matching_blocks():
        if length<6:
            continue
        phrase=content[start:start+length]
        if sum(content[i:i+length]==phrase for i in range(len(content)-length+1))==1:
            selected.update(index for _,index in page[start:start+length])
    return [words[i][1:] for i in sorted(selected)]


def preview(chunk_id, page, excerpt, kind="original"):
    passage = store.get_kb().by_id.get(chunk_id)
    if not matches(passage, excerpt):
        return None
    if kind == "local" and page == 1:
        stem = local_stem(passage)
    elif kind == "original" and page in references.locate(passage, quote=excerpt.strip("…"))["pages"]:
        root = original_root(chunk_id)
        if not root:
            return None
        stem = root / str(page)
    else:
        return None
    if not available(stem):
        return None
    words = json.loads(stem.with_suffix(".json").read_text(encoding="utf8"))
    image = b64encode(stem.with_suffix(".jpg").read_bytes()).decode()
    return {"image": "data:image/jpeg;base64," + image, "boxes": highlights(words, excerpt)}
