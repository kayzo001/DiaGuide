"""Resource bounds for the local inference service. No hardware identifiers."""
import os
from pathlib import Path


def read_limit(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def available_cpus():
    n = os.cpu_count() or 1
    if hasattr(os,"sched_getaffinity"):
        try:
            n = min(n,len(os.sched_getaffinity(0)))
        except OSError:
            pass
    quota = read_limit("/sys/fs/cgroup/cpu.max").split()
    if len(quota)==2 and all(value.isdigit() for value in quota) and int(quota[1]):
        n = min(n, int(quota[0]) // int(quota[1]))
    return max(1,n)


def memory_gib():
    sizes = []
    try:
        sizes.append(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError,OSError,ValueError):
        pass
    limit=read_limit("/sys/fs/cgroup/memory.max")
    if limit.isdigit():
        sizes.append(int(limit))
    return min(sizes, default=0) / (1024**3)


def threads(n):
    # Leave room for graph and web workers. Explicit 0 delegates to Ollama.
    return max(1,n-1) if n<=4 else min(12,n-2)

