"""Pairs from the three real test sets that rougers was measured on, by the rule of its BENCHMARKS.md.

    python bench/real.py FOLDER OUT_FOLDER    # FOLDER/{cnn,xsum,pubmed}/test.parquet; needs pyarrow

Writes OUT_FOLDER/NAME.pairs with 2,000 pairs, and NAME-all.pairs with the whole test set, for the checks. The reference
is the written summary; the prediction is the first sentences of the document: 3 for cnn, 1 for xsum, 5 for pubmed.
Texts are not in this repository. Where the files come from, 105 MB together:
  huggingface.co/datasets/abisee/cnn_dailymail          96df5e68  3.0.0/test-00000-of-00001.parquet
  huggingface.co/datasets/EdinburghNLP/xsum             7d4d486c  data/test-00000-of-00001.parquet
  huggingface.co/datasets/ccdv/pubmed-summarization     6b30a2ca  document/test-00000-of-00001.parquet
"""
import hashlib, random, re, struct, sys
from pathlib import Path

import pyarrow.parquet as pq

SETS = {
    "cnn": ("article", "highlights", 3, "04e322d2634a96dba76bf9a6294fbbe48e0b36abeae43f13d86ba2c3bebffe4e"),
    "xsum": ("document", "summary", 1, "224e9dbc6fed987759c1954603b43cb280b8d475d78893779130aa707d967ed7"),
    "pubmed": ("article", "abstract", 5, "d315d092a3b2d9eeec9cc5869f5526ade3c5b4495693f0f8c7f1de1feeb8e6c3"),
}


def sentences(text):
    parts = re.split(r"\n+|(?<=[.!?])\s+", text.replace("<S>", "").replace("</S>", "\n"))
    return [p.strip() for p in parts if p.strip()]


def write(path, pairs):
    path.write_bytes(b"".join(struct.pack("<I", len(b)) + b for pair in pairs for b in (t.encode() for t in pair)))


def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    for name, (document, summary, lead, sha256) in SETS.items():
        path = source / name / "test.parquet"
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
            sys.exit(f"{path} is another file than the one rougers was measured on")
        t = pq.read_table(path, columns=[document, summary]).to_pydict()
        pairs = [("\n".join(sentences(s)), "\n".join(sentences(d)[:lead])) for d, s in zip(t[document], t[summary])]
        chosen = [pairs[i] for i in sorted(random.Random(1729).sample(range(len(pairs)), 2000))]
        write(out / f"{name}.pairs", chosen)
        write(out / f"{name}-all.pairs", pairs)
        words = [sum(len(p[k].split()) for p in chosen) / len(chosen) for k in (0, 1)]
        lines = [sum(len(p[k].split("\n")) for p in chosen) / len(chosen) for k in (0, 1)]
        print(f"{name}: {len(pairs)} in the set; reference {words[0]:.1f} words, {lines[0]:.1f} lines; prediction {words[1]:.1f} words, {lines[1]:.1f} lines")


if __name__ == "__main__":
    main()
