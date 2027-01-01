"""The scores of rouge-score itself for a file of pairs, as `bench/native.blood` writes them.

    python check/reference.py SET.pairs OUT.bin [--stem] [--types rouge1,rouge2,rougeL,rougeLsum]
"""
import argparse, struct
from rouge_score import rouge_scorer


def texts(path):
    b, i = open(path, "rb").read(), 0
    while i < len(b):
        n, = struct.unpack_from("<I", b, i)
        yield b[i + 4:i + 4 + n].decode()
        i += 4 + n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs")
    ap.add_argument("out")
    ap.add_argument("--stem", action="store_true")
    ap.add_argument("--types", default="rouge1,rouge2,rougeL,rougeLsum")
    a = ap.parse_args()
    types = a.types.split(",")
    scorer = rouge_scorer.RougeScorer(types, use_stemmer=a.stem)
    t = list(texts(a.pairs))
    with open(a.out, "wb") as f:
        for ref, pred in zip(t[::2], t[1::2]):
            s = scorer.score(ref, pred)
            for k in types:
                f.write(struct.pack("<3d", *s[k]))


if __name__ == "__main__":
    main()
