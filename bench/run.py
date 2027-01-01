"""The native comparison: every program in turn, several turns, medians. See docs/MEASURING.md.

    python bench/run.py --out results/NAME.json --programs direct,rougers,rust-direct [--sets cnn,xsum,pubmed]
        [--types rouge1,rouge2,rougeL,rougeLsum]

Programs are started by `box` (bubblewrap) in the work folder named by BLOODROUGE_WORK, pinned with taskset. Each run
holds the lock named by BENCH_LOCK, if any, and its scores must be those of rouge-score (check/reference.py).
"""
import argparse, fcntl, json, os, statistics, subprocess, sys, time
from pathlib import Path

WORK = Path(os.environ.get("BLOODROUGE_WORK", Path(__file__).resolve().parents[2] / "bloodrouge-work"))
ALL = "rouge1,rouge2,rougeL,rougeLsum"


def commands(program):
    """Each build of a program: a label and the command line before the files."""
    if program in ("rougers", "rust-direct"):
        builds = ["base", "v3", "v3mi", "v3mifat"] + (["v3mifx"] if program == "rust-direct" else [])
        return [(b, [f"/work/bin/rivals-{b}", program.removeprefix("rust-")]) for b in builds]
    builds = [("v3", ["/work/bin/native", program])]
    if program == "direct":
        # the same choice of an allocator as the Rust programs have
        builds.append(("v3mi", ["env", "LD_PRELOAD=/work/bin/mimalloc-v3.so", "/work/bin/native", program]))
    return builds


def load():
    return float(open("/proc/loadavg").read().split()[0])


def run(cmd):
    """One run, alone on the machine as far as we can tell."""
    path = os.environ.get("BENCH_LOCK")
    while True:
        lock = open(path, "a") if path else None
        if lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
        if load() < 5:
            break
        if lock:
            lock.close()
        time.sleep(5)
    out = subprocess.run(["taskset", "-c", "4", str(WORK / "box"), *cmd], capture_output=True, text=True)
    if lock:
        lock.close()
    if out.returncode:
        sys.exit(f"{cmd}: {out.stderr}")
    return json.loads(out.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--programs", default="direct,rougers,rust-direct")
    ap.add_argument("--sets", default="cnn,xsum,pubmed")
    ap.add_argument("--types", default=ALL)
    ap.add_argument("--stem", default="no,yes")
    ap.add_argument("--turns", type=int, default=5)
    a = ap.parse_args()
    programs = a.programs.split(",")
    rows, loads, started = [], [], time.strftime("%Y-%m-%d %H:%M")
    for types in a.types.split("+"):
        for s in a.sets.split(","):
            for stem in a.stem.split(","):
                flag = ["--stem"] if stem == "yes" else []
                runs = [(p, label, c) for p in programs for label, c in commands(p)]
                cells = {}
                for turn in range(a.turns):
                    for p, label, c in runs[turn % len(runs):] + runs[:turn % len(runs)]:
                        check = ["--out", "/work/run.bin"] if turn == 0 else []
                        loads.append(load())
                        r = run([*c, f"/work/data/{s}.pairs", "--types", types, *flag, *check])
                        if check and (WORK / "run.bin").read_bytes() != (WORK / f"ref/{s}{''.join(flag)}{'' if types == ALL else '.' + types}.bin").read_bytes():
                            sys.exit(f"{p} {label} {s} {stem}: other scores than rouge-score")
                        cells.setdefault((p, label), []).append(r["ns_per_pair"])
                for (p, label), v in cells.items():
                    rows.append({"set": s, "stem": stem, "types": types, "program": p, "build": label, "ns": statistics.median(v), "range": [min(v), max(v)]})
                table([r for r in rows if (r["set"], r["stem"], r["types"]) == (s, stem, types)], programs, len(rows) == len(cells))
    Path(a.out).parent.mkdir(exist_ok=True)
    json.dump({"started": started, "turns": a.turns, "loads": [min(loads), max(loads)], "rows": rows}, open(a.out, "w"), indent=1)


def table(rows, programs, head):
    """Microseconds a pair, the fastest build of each program; then how many times as fast the first one is."""
    if head:
        print("| set | stem | types | " + " | ".join(f"{p}, µs" for p in programs) + " | " + " | ".join(f"{programs[0]} vs {p}" for p in programs[1:]) + " |")
        print("|---" * (2 + 2 * len(programs)) + "|")
    best = [min((r for r in rows if r["program"] == p), key=lambda r: r["ns"]) for p in programs]
    types = "all four" if rows[0]["types"] == ALL else rows[0]["types"]
    print(f"| {rows[0]['set']} | {rows[0]['stem']} | {types} | " + " | ".join(f"{r['ns'] / 1000:.2f} ({r['build']})" for r in best) + " | " + " | ".join(f"{r['ns'] / best[0]['ns']:.2f}" for r in best[1:]) + " |", flush=True)


if __name__ == "__main__":
    main()
