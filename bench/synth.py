"""Makes up pairs of texts in the lengths of real test sets (docs/MEASURING.md).

    python bench/synth.py WORDS.json OUTDIR

WORDS.json: a list of [word, count]. Writes OUTDIR/{cnn,xsum,pubmed}.pairs: for each text its length (u32) and its bytes,
reference and prediction in turn.
"""
import json, random, struct, sys
from itertools import accumulate
from pathlib import Path

SETS = {"cnn": (54.7, 4, 75.8, 3), "xsum": (20.9, 1, 19.9, 1), "pubmed": (205.0, 8, 150.4, 5)}


def lengths(rnd, mean, sents):
    """Words in each sentence: the total varies by about a third."""
    total = max(sents * 2, round(rnd.gauss(mean, mean * 0.3)))
    cuts = [rnd.uniform(0.5, 1.5) for _ in range(sents)]
    return [max(1, round(total * c / sum(cuts))) for c in cuts]


def dress(rnd, words):
    out = []
    for i, w in enumerate(words):
        if i == 0 or rnd.random() < 0.08:
            w = w.capitalize()
        if i == len(words) - 1:
            w += "."
        elif rnd.random() < 0.07:
            w += ","
        elif rnd.random() < 0.02:
            w = rnd.choice(['"%s"', "(%s)", "‘%s’"]) % w
        out.append(w)
    return " ".join(out)


def main():
    table = json.load(open(sys.argv[1]))
    words, cum = [w for w, _ in table], list(accumulate(c for _, c in table))
    out = Path(sys.argv[2])
    for name, (rw, rs, pw, ps) in SETS.items():
        rnd = random.Random(f"bloodrouge {name}")
        draw = lambda n: rnd.choices(words, cum_weights=cum, k=n)
        blob = bytearray()
        for _ in range(2000):
            ref = [draw(n) for n in lengths(rnd, rw, rs)]
            flat = [w for s in ref for w in s]
            pred = []
            for n in lengths(rnd, pw, ps):
                s = []
                while len(s) < n:
                    if rnd.random() < 0.15:  # a phrase of the reference
                        at = rnd.randrange(len(flat))
                        s += flat[at:at + rnd.randint(1, 6)]
                    else:
                        s += draw(rnd.randint(1, 4))
                pred.append(s[:n])
            for text in (ref, pred):
                b = "\n".join(dress(rnd, s) for s in text).encode()
                blob += struct.pack("<I", len(b)) + b
        (out / f"{name}.pairs").write_bytes(blob)


if __name__ == "__main__":
    main()
