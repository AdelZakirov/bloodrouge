"""Random pairs of texts: every score of bloodrouge must have the bits, and the types, of rouge-score's.

    python check/random_pairs.py --words WORDS.json [--pairs 100000] [--seed 1] [--jobs 8] [--long]
    python check/random_pairs.py --file SET.pairs    # the pairs of a file instead, see bench/real.py

Every pair is scored for rouge1 to rouge9, rougeL and rougeLsum, with and without stemming, one by one and in a batch.
"""
import argparse, json, multiprocessing, random, struct, sys

from bloodrouge import rouge_scorer as ours
from rouge_score import rouge_scorer as google

TYPES = ["rouge%d" % n for n in range(1, 10)] + ["rougeL", "rougeLsum"]
ENDINGS = ["", "s", "es", "ed", "ing", "ly", "ness", "ation", "ational", "ies", "ied", "iveness", "ousli", "biliti", "logi", "e", "ll", "y", "'s"]
GAPS = [" ", " ", " ", " ", "  ", ", ", ". ", "-", "\n", ".\n", "\n\n", "\r\n", "\t", "’", " ", " ", "_"]
ODD = ["K", "İ", "é", "Σ", "中文", "\U0001f600", "\ud800", "\udfff", "Ａ", "١", "ß", "\x00", "\x1c", "\x85", "ﬁ"]
WORDS = []
GIVEN = []
SIZES = [0, 1, 3, 10, 30, 30, 80, 80, 200]


def words(r, n, variety):
    out = []
    for _ in range(n):
        k = r.random()
        if k < 0.55:
            out.append("w%d" % r.randrange(variety))
        elif k < 0.6:
            # words that are told apart only by their second half
            out.append("internat" + "".join(r.choice("abcdefghi") for _ in range(r.randint(1, 5))) + r.choice(ENDINGS))
        elif k < 0.95:
            w = WORDS[int(len(WORDS) * r.random() ** 3) % max(1, variety * 20)] if r.random() < 0.7 else r.choice(WORDS)
            out.append(w + r.choice(ENDINGS) if r.random() < 0.3 else w)
        elif k < 0.97:
            out.append("".join(r.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(r.randint(1, 40))))
        else:
            out.append(r.choice(ODD) + r.choice(["", "ing", "a"]))
        if r.random() < 0.1:
            out[-1] = r.choice([out[-1].upper(), out[-1].capitalize()])
    return out


def text(r, ws, lines):
    return "".join(w + (r.choice(GAPS) if r.random() < 0.3 else " ") for w in ws).replace("\n", "\n" if lines else " ")


def pair(r):
    size = r.choice(SIZES)
    variety = r.choice([2, 5, 30, 300])
    a = words(r, r.randint(0, size), variety)
    if r.random() < 0.7:
        # a prediction made from the target: parts of it in another order, with other words between
        b = []
        while len(b) < len(a) * r.choice([0.3, 1, 1.5]) and a:
            at = r.randrange(len(a))
            b += a[at : at + r.randint(1, 12)] + words(r, r.randint(0, 4), variety)
    else:
        b = words(r, r.randint(0, size), variety)
    lines = r.random() < 0.7
    a, b = text(r, a, lines), text(r, b, lines)
    return (a, b) if r.random() < 0.5 else (b, a)


def read(path):
    blob, texts, at = open(path, "rb").read(), [], 0
    while at < len(blob):
        (n,) = struct.unpack_from("<I", blob, at)
        texts.append(blob[at + 4 : at + 4 + n].decode())
        at += 4 + n
    return list(zip(texts[::2], texts[1::2]))


def work(job):
    seed, n = job
    r = random.Random(seed)
    for stem in (False, True):
        reference = google.RougeScorer(TYPES, use_stemmer=stem)
        mine = ours.RougeScorer(TYPES, use_stemmer=stem)
        pairs = GIVEN[seed : seed + n] if GIVEN else [pair(r) for _ in range(n)]
        batch = mine.score_batch([a for a, _ in pairs], [b for _, b in pairs], threads=2)
        for (a, b), together in zip(pairs, batch):
            # repr gives every bit of a float, and tells 0 from 0.0
            want = repr(reference.score(a, b))
            if repr(mine.score(a, b)) != want or repr(together) != want:
                return "seed %d stem %s\n%r\n%r\nrouge-score: %s\nbloodrouge: %s\nin a batch: %s" % (seed, stem, a, b, want, mine.score(a, b), together)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", type=int, default=100000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--words", help="a list of words: JSON, or text with white space between them")
    ap.add_argument("--file")
    ap.add_argument("--long", action="store_true")
    a = ap.parse_args()
    if a.long:
        SIZES[:] = [500, 1000, 2000]
    per_job = 5 if a.long else 250
    jobs = [(a.seed * 1000000 + i, per_job) for i in range(-(-a.pairs // per_job))]
    if a.file:
        GIVEN.extend(read(a.file))
        jobs = [(i, 50) for i in range(0, len(GIVEN), 50)]
    else:
        text = open(a.words).read()
        WORDS.extend(json.loads(text) if a.words.endswith(".json") else text.split())
    with multiprocessing.get_context("fork").Pool(a.jobs) as pool:
        for i, bad in enumerate(pool.imap_unordered(work, jobs)):
            if bad:
                print(bad)
                pool.terminate()
                sys.exit(1)
    print("%d pairs for each of %d types, with and without stemming: no difference" % (len(GIVEN) or per_job * len(jobs), len(TYPES)))


if __name__ == "__main__":
    main()
