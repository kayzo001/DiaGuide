"""Recompute proposed v2 to v3 graph evidence links in a separate review file."""
from pathlib import Path
import json
import re


def read(path):
    return Path(path).read_text(encoding="utf8")


from collections import defaultdict, Counter
def words(s):
 w=re.findall(r'\w+',s.lower())
 return set(zip(w,w[1:],w[2:],w[3:]))
old={c['chunk_id']:c for c in map(json.loads,read('data/v2/step3_chunks/chunks.jsonl').splitlines())}
new=defaultdict(list)
for c in map(json.loads,read('data/v3/chunks.jsonl').splitlines()):
 new[c['metadata']['doc_id']].append((c['chunk_id'],words(c['texte'])))
mapping={}
for i,c in old.items():
 w=words(c['texte'])
 matches=sorted(((len(w&v),k) for k,v in new[c['metadata']['doc_id']]),reverse=True)
 mapping[i]=[k for n,k in matches[:3] if n>=max(3,len(w)*0.12)]
rows=json.loads(read('data/v3/candidates.json'))
for r in rows:
 r['chunks']=sorted({k for i in r['ids'] for k in mapping[i]})
print(len(rows),sum(not r['chunks'] for r in rows),Counter(r['typ'] for r in rows))
Path('data/v3/candidates.proposed.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')

