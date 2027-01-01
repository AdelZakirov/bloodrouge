"""Writes docs/RESULTS.md from results/*.json.    python bench/tables.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALL = "rouge1,rouge2,rougeL,rougeLsum"
SETS = ["real/xsum", "real/cnn", "real/pubmed"]


def load(name):
    return json.load(open(ROOT / f"results/{name}.json"))


def name(s):
    return {"real/xsum": "XSum", "real/cnn": "CNN/DailyMail", "real/pubmed": "PubMed"}[s]


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows]) + "\n"


def times(x):
    """How many times as fast; below 5% it is a draw."""
    return "draw" if 1 / 1.05 < x < 1.05 else f"{x:.2f}×" if x < 10 else f"{x:.0f}×"


def main():
    native, by_type, python = load("native"), load("native-types"), load("python")

    def best(rows, program, **where):
        """The fastest build."""
        return min((r["ns"] for r in rows["rows"] if r["program"] == program and all(r[k] == v for k, v in where.items())), default=None) / 1000

    def through(what, package, **where):
        return next(r for r in python["rows"] if r["what"] == what and r["package"] == package and all(r[k] == v for k, v in where.items()))

    cells = [(s, stem) for s in SETS for stem in ("no", "yes")]
    out = [HEAD]

    out.append("## From the direct port to the package\n\nNative programs, one thread, µs a pair for rouge1, rouge2, rougeL and rougeLsum together; less is better. The two direct ports are ours:\nGoogle's code step by step, a string for each word and hash maps of strings, in Blood and in Rust. They compare these two programs, not\nall that can be written in either language: rougers is Rust too, made to be fast, and is faster than both.\n")
    steps = ["direct", "rust-direct", "rougers", "bits", "cold", "fast"]
    rows = []
    for s, stem in cells:
        t = {p: best(native, p, set=s, stem=stem) for p in steps}
        rows.append([name(s), stem] + [f"{t[p]:.2f}" for p in steps] + [times(t["rust-direct"] / t["direct"]), times(t["rougers"] / t["direct"]), times(t["direct"] / t["fast"]), times(t["rougers"] / t["fast"])])
    out.append(table(["set", "stemming", "direct port, Blood", "direct port, Rust", "rougers", "+ bit-parallel LCS", "+ word numbers, SIMD, new stemmer", "+ stems remembered = bloodrouge",
                      "Blood against Rust, direct", "direct port against rougers", "bloodrouge against the direct port", "**bloodrouge against rougers**"], rows))

    out.append("\n## Each type alone\n\nNative, one thread, µs a pair.\n")
    rows = []
    for types in ALL.split(","):
        for s, stem in cells:
            t = {p: best(by_type, p, set=s, stem=stem, types=types) for p in ("direct", "rust-direct", "rougers", "fast")}
            rows.append([types, name(s), stem] + [f"{v:.2f}" for v in t.values()] + [times(t["rust-direct"] / t["direct"]), times(t["rougers"] / t["fast"])])
    out.append(table(["type", "set", "stemming", "direct port, Blood", "direct port, Rust", "rougers", "bloodrouge", "Blood against Rust, direct", "**bloodrouge against rougers**"], rows))

    out.append("\n## Through Python\n\n`score` in a loop on one thread, µs a pair, all four types.\n")
    rows = []
    for s, stem in cells:
        t = {p: through("score", p, set=s, stem=stem, types=ALL)["us"] for p in ("rouge_score", "rapidrouge", "rouge_score_rs", "bloodrouge")}
        rows.append([name(s), stem] + [f"{v:.2f}" for v in t.values()] + [times(t[p] / t["bloodrouge"]) for p in ("rouge_score", "rapidrouge", "rouge_score_rs")])
    out.append(table(["set", "stemming", "rouge-score", "rapidrouge", "rouge-score-rs", "bloodrouge", "against rouge-score", "against rapidrouge", "**against rouge-score-rs**"], rows))

    out.append("\nOnly rouge1, rouge2 and rougeL without stemming, which is all that rouge-rust has.\n")
    rows = []
    for s in SETS:
        t = {p: through("score", p, set=s, types="rouge1,rouge2,rougeL")["us"] for p in ("fast_rouge", "rouge_score_rs", "bloodrouge")}
        rows.append([name(s)] + [f"{v:.2f}" for v in t.values()] + [times(t[p] / t["bloodrouge"]) for p in ("fast_rouge", "rouge_score_rs")])
    out.append(table(["set", "rouge-rust", "rouge-score-rs", "bloodrouge", "against rouge-rust", "against rouge-score-rs"], rows))

    out.append("\n`score_batch` of 20,000 pairs (the 2,000 ten times), µs a pair, by threads. One thread makes the Python objects of the answer, in both packages.\n")
    rows = []
    for s, stem in cells:
        row = [name(s), stem]
        for n in (1, 8, 24):
            a, b = (through("batch", p, set=s, stem=stem, threads=n)["us"] for p in ("rouge_score_rs", "bloodrouge"))
            row += [f"{a:.2f}", f"{b:.2f}", times(a / b)]
        rows.append(row)
    out.append(table(["set", "stemming"] + [x for n in (1, 8, 24) for x in (f"rouge-score-rs, {n}", f"bloodrouge, {n}", f"{n}")], rows))

    t = {p: through("bootstrap", p)["us"] / 1000 for p in ("rouge_score", "rouge_score_rs", "bloodrouge")}
    out.append("\n`BootstrapAggregator` on 2,000 scores of four types, 1,000 samples, ms.\n")
    out.append(table(["rouge-score", "rouge-score-rs", "bloodrouge", "against rouge-score-rs"], [[f"{v:.1f}" for v in t.values()] + [times(t["rouge_score_rs"] / t["bloodrouge"])]]))

    out.append("\nrougeLsum of two texts of 20,000 words: what the process grows by, and the time. Texts of this length without line breaks are rare.\n")
    rows = []
    for what, texts in (("memory", "no line break"), ("lines", "one line break in the prediction")):
        a, b = (through(what, p) for p in ("rouge_score_rs", "bloodrouge"))
        rows.append([texts] + [f"{r['mb']:.0f} MB, {r['ms']:.0f} ms" for r in (a, b)])
    out.append(table(["texts", "rouge-score-rs", "bloodrouge"], rows))
    out.append(f"\nStarted {native['started']} (native), {by_type['started']} (each type), {python['started']} (Python); load before the runs "
               f"{min(x['loads'][0] for x in (native, by_type, python))} to {max(x['loads'][1] for x in (native, by_type, python))}.\n")
    (ROOT / "docs/RESULTS.md").write_text("\n".join(out))


HEAD = """# Results

Made by `bench/tables.py` from `results/`; the rules are in [MEASURING.md](MEASURING.md). i7-13700, one fast core where not said
otherwise. The texts are real: 2,000 pairs from each of the three test sets that rougers was measured on, chosen and cut by its
rule (`bench/real.py`; words in the reference and the prediction: XSum 21 and 20, CNN/DailyMail 55 and 76, PubMed 205 and 150).
Its own published times are from another machine. Of each rival the fastest build counts. In the first turn of every
cell the scores of every native program and build were compared with those of rouge-score, and had the same bits.
"""

if __name__ == "__main__":
    main()
