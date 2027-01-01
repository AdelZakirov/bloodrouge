"""The comparison through Python. See docs/MEASURING.md.

    python bench/python.py --out results/python.json [--turns 5] [--parts score,batch,bootstrap,memory]

Every measurement is a process of its own, started by `box` in the work folder, under the shared lock (see bench/run.py).
"""
import argparse, fcntl, json, os, statistics, subprocess, sys, time
from pathlib import Path

from run import ALL, WORK, load

CPUS = {1: "4", 8: "0,2,4,6,8,10,12,14", 24: "0-23"}
NAMES = {"rouge_score": "rouge-score", "rouge_score_rs": "rouge-score-rs", "fast_rouge": "rouge-rust", "rapidrouge": "rapidrouge", "bloodrouge": "bloodrouge"}


def run(package, what, data, types, stem, threads):
    path = os.environ.get("BENCH_LOCK")
    while True:
        lock = open(path, "a") if path else None
        if lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
        if load() < (5 if threads == 1 else 24):
            break
        if lock:
            lock.close()
        time.sleep(5)
    out = subprocess.run(["taskset", "-c", CPUS[threads], str(WORK / "box"), "python3", "bench/python_one.py", package, what, f"/work/data/{data}.pairs", types, stem, str(threads)],
                         capture_output=True, text=True, env={**os.environ, "RAYON_NUM_THREADS": str(threads)})
    if lock:
        lock.close()
    if out.returncode:
        sys.exit(f"{package} {what}: {out.stderr}")
    return json.loads(out.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--turns", type=int, default=5)
    ap.add_argument("--sets", default="cnn,xsum,pubmed")
    ap.add_argument("--parts", default="score,three,batch,bootstrap,memory")
    a = ap.parse_args()
    rows, loads, started = [], [], time.strftime("%Y-%m-%d %H:%M")

    def measure(packages, what, data="", types=ALL, stem="no", threads=1, unit="us"):
        got = {p: [] for p in packages}
        for turn in range(a.turns):
            for p in packages[turn % len(packages):] + packages[:turn % len(packages)]:
                loads.append(load())
                got[p].append(run(p, what, data, types, stem, threads))
        for p, v in got.items():
            keys = [k for k in v[0] if k != "package"]
            rows.append({"what": what, "set": data, "types": types, "stem": stem, "threads": threads, "package": p,
                         **{k: statistics.median(x[k] for x in v) for k in keys}, "range": [min(x[keys[0]] for x in v), max(x[keys[0]] for x in v)]})
        last = rows[-len(packages):]
        for k in keys:
            print(f"| {what}, {k} | {data} | {stem} | {threads} | " + " | ".join(f"{NAMES[r['package']]} {r[k]:.2f}" for r in last) + " |", flush=True)

    parts, sets = a.parts.split(","), a.sets.split(",")
    for s in sets:
        for stem in ("no", "yes"):
            if "score" in parts:
                measure(["rouge_score", "rapidrouge", "rouge_score_rs", "bloodrouge"], "score", s, stem=stem)
            if "batch" in parts:
                for threads in (1, 8, 24):
                    measure(["rouge_score_rs", "bloodrouge"], "batch", s, stem=stem, threads=threads)
        if "three" in parts:
            # all that rouge-rust has
            measure(["fast_rouge", "rouge_score_rs", "bloodrouge"], "score", s, types="rouge1,rouge2,rougeL")
    if "bootstrap" in parts:
        measure(["rouge_score", "rouge_score_rs", "bloodrouge"], "bootstrap")
    if "memory" in parts:
        measure(["rouge_score_rs", "bloodrouge"], "memory", types="rougeLsum")
        measure(["rouge_score_rs", "bloodrouge"], "lines", types="rougeLsum")
    Path(a.out).parent.mkdir(exist_ok=True)
    json.dump({"started": started, "turns": a.turns, "loads": [min(loads), max(loads)], "rows": rows}, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
