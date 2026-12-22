"""Measure fixed synthetic follow-ups through the local chat API. No transcript logs."""
import argparse
import json
import statistics
import time
from urllib.request import Request, urlopen


PAIR = "Comment le sport et le sommeil affectent-ils la glycémie ?"
CASES = [
    ("two topics", PAIR, []),
    ("second question", "Deuxième question", [PAIR]),
    ("detailed", "En détail, comment le sommeil affecte-t-il la glycémie ?", []),
    ("topic switch", "Et les glucides ?", [PAIR, "Deuxième question"]),
]


def run(port, repeat):
    url = f"http://127.0.0.1:{port}/api/chat"
    times = {label: [] for label, _, _ in CASES}
    first = {}
    for _ in range(repeat):
        for label, question, prior in CASES:
            payload = dict(question=question, history=[dict(role="user", content=q) for q in prior])
            request = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            start = time.perf_counter()
            with urlopen(request, timeout=600) as response:
                answer = json.load(response)
            elapsed = time.perf_counter() - start
            if (answer["status"] != "answered" or answer.get("alert") or not answer["sources"]
                    or not answer.get("claims") or not all(c["gardee"] for c in answer["claims"])):
                raise RuntimeError(f"{label}: no fully verified answer. Check local services and sources.")
            result = answer["answer"], [s["chunk_id"] for s in answer["sources"]]
            if first.setdefault(label, result) != result:
                print(f"{label}: answer or citations changed")
            times[label].append(elapsed)
            print(f"{label}: {elapsed:.2f}s, {len(result[1])} citations", flush=True)
    for label, values in times.items():
        print(f"{label}: median {statistics.median(values):.2f}s over {len(values)} runs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18520)
    parser.add_argument("--repeat", type=int, default=3, choices=range(1, 11))
    args = parser.parse_args()
    run(args.port, args.repeat)
