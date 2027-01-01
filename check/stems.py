"""The stemmer against NLTK's on word lists and made-up words.

    python check/stems.py [--random 1000000] LIST...    # one word a line, or a JSON list
"""
import argparse, json, multiprocessing, random, re, sys

from bloodrouge import tokenizers
from nltk.stem.porter import PorterStemmer

PARTS = """a e i o u y b l s t z w x 7 al ic iv ou at iz bl ab ib ed ing eed ies ied sses ational tional enci anci izer bli alli entli eli ousli ization
ation ator alism iveness fulness ousness aliti iviti biliti fulli logi icate ative alize iciti ical ful ness ance ence er able ible ant ement ment ent sion
tion ion ism ate iti ous ive ize ll ss pp tt""".split()


def work(words):
    ours, nltk = tokenizers.DefaultTokenizer(True), PorterStemmer()
    got = ours.tokenize(" ".join(words))
    for w, mine in zip(words, got, strict=True):
        want = nltk.stem(w) if len(w) > 3 else w
        if mine != want:
            return "%s: %s, NLTK %s" % (w, mine, want)


def made_up(seed):
    r = random.Random(seed)
    some = lambda: "".join(r.choice(PARTS[:14] if r.random() < 0.5 else PARTS) for _ in range(r.randint(1, 7)))
    letters = lambda: "".join(r.choice("aeiouybcdlstz09") for _ in range(r.randint(1, 20)))
    return work([some() if r.random() < 0.8 else letters() for _ in range(5000)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--random", type=int, default=1000000)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("lists", nargs="*")
    a = ap.parse_args()
    words = set()
    for path in a.lists:
        text = open(path).read()
        words.update(w for entry in (json.loads(text) if path.endswith(".json") else text.split()) for w in re.findall("[a-z0-9]+", entry.lower()))
    words = sorted(words)
    with multiprocessing.get_context("fork").Pool(a.jobs) as pool:
        for bad in list(pool.imap(work, [words[i : i + 5000] for i in range(0, len(words), 5000)])) + list(pool.imap(made_up, range(a.random // 5000))):
            if bad:
                sys.exit(bad)
    print("%d different words from lists and %d made-up ones: no difference" % (len(words), a.random // 5000 * 5000))


if __name__ == "__main__":
    main()
