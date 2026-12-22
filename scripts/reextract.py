"""Complete local V3 scan. Save the raw model responses without publishing them."""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from diaguide import config, graph, medical, references, store


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def inventory():
    chunks = store.load_chunks()
    with config.INVENTORY_PATH.open(encoding="utf-8-sig") as stream:
        expected = {r["id"]:int(r["chunks"]) for r in csv.DictReader(stream,delimiter=";")}
    counts = Counter(c["metadata"]["doc_id"] for c in chunks)
    if counts != expected or store.removed_docs() or len(set(c["chunk_id"] for c in chunks))!=len(chunks):
        raise ValueError("Check inventory, withdrawals or duplicate IDs")
    evidence = defaultdict(dict)
    manifest = {}
    for c in chunks:
        doc = c["metadata"]["doc_id"]
        cid = c["chunk_id"]
        sentences = medical.evidence_sentences(c)
        valid = [q for q in sentences if medical.eligible_sentence(q)]
        manifest[cid] = dict(doc=doc, fingerprint=references.fingerprint(c), scanned=len(sentences), eligible=valid)
        for q in valid:
            evidence[doc].setdefault(q,[]).append(cid)
    return manifest,evidence


def run(folder, previous=None):
    folder.mkdir(parents=True,exist_ok=True)
    manifest,evidence = inventory()
    if previous:
        old=json.loads((previous/"manifest.json").read_text(encoding="utf8"))["manifest"]
        if set(old)!=set(manifest) or any(old[k]["fingerprint"]!=v["fingerprint"] for k,v in manifest.items()):
            raise ValueError("Corpus changed")
        for cid,x in manifest.items():
            x["eligible"]=[q for q in x["eligible"] if q not in old[cid]["eligible"]]
        evidence=defaultdict(dict)
        for cid,x in manifest.items():
            for q in x["eligible"]:
                evidence[x["doc"]].setdefault(q,[]).append(cid)
    engine = graph.extraction_model()
    meta=dict(model=engine.model, prompt=graph.EXTRACT_PROMPT, schema=graph.extraction_schema(medical.SCHEMA),
              engine={Path(m.__file__).name:hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                      for m in (graph,medical)}, manifest=manifest)
    path = folder/"manifest.json"
    if path.exists() and json.loads(path.read_text(encoding="utf8"))!=meta:
        raise ValueError("Run inputs changed")
    save(path,meta)
    batches = [(doc,list(rows)[i:i+6]) for doc,rows in evidence.items() for i in range(0,len(rows),6)]
    print(len(manifest),"chunks",len(batches),"batches",flush=True)
    for n,(doc,quotes) in enumerate(batches,1):
        path = folder/f"batch-{n:03d}.json"
        if path.exists():
            continue
        prompt = graph.EXTRACT_PROMPT.format(schema=json.dumps(medical.SCHEMA),text="\n\n".join(quotes))
        for attempt in range(3):
            try:
                msg = engine.invoke(prompt)
                raw = json.loads(msg.content)
                if not isinstance(raw.get("relations"),list) or msg.response_metadata.get("done_reason")=="length":
                    raise ValueError("Malformed or truncated")
                break
            except Exception:
                if attempt == 2:
                    raise
        save(path,dict(doc=doc,inputs={q:evidence[doc][q] for q in quotes},output=raw,
                       model=msg.response_metadata.get("model"),reason=msg.response_metadata.get("done_reason")))
        print(n,len(batches),doc,len(raw["relations"]),flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else None)
