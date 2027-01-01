"""One measurement through Python, in a process of its own; `bench/python.py` starts it. Prints a line of JSON.

    python bench/python_one.py PACKAGE WHAT FILE.pairs TYPES STEM THREADS

WHAT: `score`, a loop over the pairs; `batch`, score_batch; `bootstrap`, BootstrapAggregator on 2,000 scores;
`memory`, the growth of the process for one pair of texts of 20,000 words without line breaks; `lines`, the same with
one line break in the middle of the prediction.
"""
import importlib, json, random, resource, struct, sys, time

package, what, path, types, stem, threads = sys.argv[1:]
types, stem, threads = types.split(","), stem == "yes", int(threads)


def read(path):
    blob, texts, at = open(path, "rb").read(), [], 0
    while at < len(blob):
        (n,) = struct.unpack_from("<I", blob, at)
        texts.append(blob[at + 4 : at + 4 + n].decode())
        at += 4 + n
    return texts[::2], texts[1::2]


def scorer():
    if package == "fast_rouge":
        import fast_rouge

        assert types == ["rouge1", "rouge2", "rougeL"] and not stem
        return fast_rouge
    return importlib.import_module(package + ".rouge_scorer").RougeScorer(types, use_stemmer=stem)


def rounds(f, n):
    """Seconds a round: a warm-up of half a second, then the median of 7 rounds of 50 ms or more."""
    start = time.perf_counter()
    one = lap(f)
    if one > 20:
        return one / n
    while time.perf_counter() - start < 0.5:
        one = lap(f)
    passes = int(0.05 / one) + 1
    return sorted(sum(lap(f) for _ in range(passes)) / passes for _ in range(7 if one < 3 else 3))[len(range(7 if one < 3 else 3)) // 2] / n


def lap(f):
    t = time.perf_counter()
    f()
    return time.perf_counter() - t


if what in ("memory", "lines"):
    r = random.Random(1)
    a, b = (" ".join("w%d" % r.randrange(3000) for _ in range(20000)) for _ in range(2))
    if what == "lines":
        b = b[:60000] + "\n" + b[60000:]
    s = scorer()
    s.score("a b", "b a")
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t = time.perf_counter()
    s.score(a, b)
    out = {"ms": (time.perf_counter() - t) * 1000, "mb": (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before) / 1024}
elif what == "bootstrap":
    import numpy as np

    scoring = importlib.import_module(package + ".scoring")
    r = random.Random(1)
    rows = [{t: scoring.Score(r.random(), r.random(), r.random()) for t in types} for _ in range(2000)]

    def aggregate():
        np.random.seed(1)
        a = scoring.BootstrapAggregator()
        for row in rows:
            a.add_scores(row)
        return a.aggregate()

    out = {"us": rounds(aggregate, 1) * 1e6}
else:
    targets, predictions = read(path)
    if package in ("rouge_score", "rapidrouge"):
        # the slow ones: enough of the same pairs for a second a round
        targets, predictions = targets[:400], predictions[:400]
    s = scorer()
    if what == "batch":
        more = {"threads": threads} if package == "bloodrouge" else {}
        # enough pairs to keep many threads busy
        targets, predictions = targets * 10, predictions * 10
        f = lambda: s.score_batch(targets, predictions, **more)
    else:
        pairs = list(zip(targets, predictions))

        def f():
            for t, p in pairs:
                s.score(t, p)

    out = {"us": rounds(f, len(targets)) * 1e6}
print(json.dumps({"package": package, **out}))
