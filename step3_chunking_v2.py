"""Build candidate passages with BGE-M3 and 50 shared body tokens."""
from pathlib import Path
from collections import Counter
from tokenizers import Tokenizer
import csv, hashlib, re, json

CLEAN_DIR = Path("data/v2/step2_clean")
import os
OUTPUT_DIR = Path(os.environ.get("DG_CHUNK_OUTPUT", "data/v3"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
tokenizer = Tokenizer.from_file("data/bge-m3-tokenizer.json")
ALLOWED = {"OMS", "ADA", "FID", "HAS", "NIDDK",
           "Ministère de la Santé et de la Protection Sociale (Maroc)"}

def parse_yaml_and_body(raw_text: str) -> tuple[dict, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_text, re.DOTALL)
    if not match:
        return {}, raw_text
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, match.group(2).strip()



def windows(body, prefix):
    encoded = tokenizer.encode(body, add_special_tokens=False)
    offsets = encoded.offsets
    total = len(offsets)
    start = 0
    # Reserve a small margin for differences at subword boundaries.
    size = 493 - len(tokenizer.encode(prefix).ids)
    while start < total:
        remaining = total - start
        n = max(1, (remaining-51)//(size-50)+1)
        end = start + 50 + (remaining-50+n-1)//n
        if end < total:
            # Cut on word boundaries on both sides of the overlap when possible.
            def boundary(i):
                return i > 0 and offsets[i][0] > offsets[i-1][0] and body[offsets[i][0]-1].isspace()
            choices = [k for k in range(max(start+251,end-36), min(total,start+size+1,end+37))
                       if boundary(k) and boundary(k-50)]
            if choices:
                end = min(choices,key=lambda k:abs(end-k))
        a = offsets[start][0]
        b = len(body) if end == total else offsets[end][0]
        text = body[a:b].strip()
        count = len(tokenizer.encode(prefix+text).ids)
        if count > 500 or not text:
            raise ValueError((start,end,count))
        yield text, start, end, a, count
        if end == total:
            break
        start = end-50


all_chunks = []
files = sorted(CLEAN_DIR.glob("*.md")) + sorted(Path("data/approved").glob("*.md"))
if not files:
    raise ValueError("Missing cleaned documents")
for file_path in files:
    meta, body = parse_yaml_and_body(file_path.read_text(encoding="utf-8"))
    doc_id = meta.pop("id")
    if (not body or meta["organisme"] not in ALLOWED or not meta.get("url")
            or meta.get("langue") not in ("fr","en") or not meta.get("licence")):
        raise ValueError(doc_id)
    if doc_id in {c["metadata"]["doc_id"] for c in all_chunks}:
        raise ValueError(f"Duplicate id {doc_id}")
    meta["doc_id"] = doc_id
    meta.setdefault("priorite","normale")
    meta["annee"] = meta.get("annee") or "n.d."
    prefix = f"[Source: {meta['organisme']} ({meta['annee']}) | Document: {meta['titre']}]\n"
    headings = list(re.finditer(r"^#+\s+(.+)$",body,re.M))
    for idx,(text,start,end,a,count) in enumerate(windows(body,prefix)):
        section = next((h[1][:150] for h in reversed(headings) if h.start() <= a), "Général")
        header = prefix
        if count < 300:
            header += f"[URL: {meta['url']}]\n"
            count = len(tokenizer.encode(header+text).ids)
        digest = hashlib.sha256((header+text).encode()).hexdigest()[:12]
        all_chunks.append(dict(chunk_id=f"{doc_id}_v3_{idx:04d}_{digest}",text=header+text,texte=text,
                               metadata=dict(meta,section=section,token_start=start,token_end=end,tokens=count)))
counts = Counter(c["metadata"]["doc_id"] for c in all_chunks)
with open("sources_inventory.csv",encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f,delimiter=";"))
for path in sorted(Path("data/approved").glob("*.md")):
    m, _ = parse_yaml_and_body(path.read_text(encoding="utf8"))
    rows.append({k:m.get(k,"") for k in rows[0]} | {"format_source":"Markdown"})
if set(counts) != {d["id"] for d in rows}:
    raise ValueError("Inventory mismatch")
with (OUTPUT_DIR/"sources_inventory.csv").open("w",encoding="utf8",newline="") as f:
    w = csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=";")
    w.writeheader()
    w.writerows(dict(d,chunks=counts[d["id"]]) for d in rows)
with (OUTPUT_DIR/"chunks.jsonl").open("w",encoding="utf8",newline="\n") as f:
    for c in all_chunks:
        f.write(json.dumps(c,ensure_ascii=False)+"\n")
print(len(all_chunks),[(c["chunk_id"],c["metadata"]["tokens"]) for c in all_chunks if c["metadata"]["tokens"]<300])
