"""The corners of the interface: the same calls on rouge-score and bloodrouge must give the same answers or errors.

    NLTK_DATA=... python check/edges.py
"""
import copy, gc, os, pickle, re, sys

import numpy as np
import bloodrouge.rouge_scorer, bloodrouge.scoring, bloodrouge.tokenize, bloodrouge.tokenizers
import rouge_score.rouge_scorer, rouge_score.scoring, rouge_score.tokenize, rouge_score.tokenizers
from nltk.stem.porter import PorterStemmer

ALL = ["rouge1", "rouge2", "rouge9", "rougeL", "rougeLsum"]
FOX, LOG = "The quick brown foxes jumped over the lazy dog.\nIt slept.", "The quick brown dog jumps on the log.\nThen it sleeps, and sleeps."


class Package:
    def __init__(self, p):
        self.scorer, self.scoring, self.tokenize, self.tokenizers = p.rouge_scorer, p.scoring, p.tokenize, p.tokenizers


class Cutter:
    def stem(self, word):
        return word[:3]


def cases():
    """Names and functions of a package."""
    for types in (ALL, tuple(ALL), [], ["rougeLsum"], ["rougeL", "rougeL"], ["rouge0"], ["rouge10"], ["rouge"], ["rouge1", "nonsense"], ["rouge1\n"], [b"rouge1"], [b"rougeL"],
                  ["rougeLSum"], [1], [None], "rouge1", {"rouge1": 1}, iter(["rouge1"]), None, [np.str_("rouge2")], ["rouge1"] * 70, ["rouge١"], ["Rouge1"]):
        yield f"types {types!r}", lambda p, t=types: p.scorer.RougeScorer(copy.copy(t) if not hasattr(t, "__next__") else iter(["rouge1"])).score(FOX, LOG)
    texts = ["", " ", "\n", "\n\n\n", "...", "a", "a\n", "\na", "a\n\nb", "K", "İ", "\ud800a", "a\udfff\nb", "x\x00y", "a\r\nb", "a b", b"", b"Running \xe2\x84\xaa dogs\nran", b"\xff", "Running Kelvin dogs\nran",
             None, 5, ["a"], np.str_("Running dogs\nran"), bytearray(b"a"), "A" * 17, "internationalizations of " * 3, "a b " * 200]
    for types in (ALL, ["rougeLsum"], ["rouge1"], []):
        for stem in (False, True):
            for t in texts:
                yield f"text {t!r:.40} {types} {stem}", lambda p, t=t, y=types, s=stem: p.scorer.RougeScorer(y, use_stemmer=s).score(t, LOG)
                yield f"prediction {t!r:.40} {types} {stem}", lambda p, t=t, y=types, s=stem: p.scorer.RougeScorer(y, use_stemmer=s).score(FOX, t)
                yield f"both {t!r:.40} {types} {stem}", lambda p, t=t, y=types, s=stem: p.scorer.RougeScorer(y, use_stemmer=s).score(t, t)
    for stem in (False, True):
        make = lambda p, types=ALL, s=stem, **k: p.scorer.RougeScorer(types, use_stemmer=s, **k)
        yield "multi", lambda p, m=make: m(p).score_multi([LOG, FOX, "the dog", ""], FOX)
        yield "multi, equal F1", lambda p, m=make: m(p).score_multi(["a b c d", "a", "x y", "a b c d"], "a b")
        yield "multi, equal F1, other precision", lambda p, m=make: m(p, ["rouge1"]).score_multi(["a b c d e f", "a b c", "a"], "a z y")
        yield "multi, ints and floats", lambda p, m=make: m(p).score_multi(["", "z"], "a")
        yield "multi, floats and ints", lambda p, m=make: m(p).score_multi(["z", ""], "a")
        yield "multi, none", lambda p, m=make: m(p).score_multi([], "a")
        yield "multi, no types", lambda p, m=make: m(p, []).score_multi([], "a")
        yield "multi, a string", lambda p, m=make: m(p).score_multi("abc", "a")
        yield "multi, a generator", lambda p, m=make: m(p).score_multi((x for x in [FOX, LOG]), "the dog")
        yield "multi, bytes", lambda p, m=make: m(p).score_multi([b"a b", "a"], "a")
        yield "multi, None", lambda p, m=make: m(p).score_multi(["a", None], "a")
        yield "sentences", lambda p, m=make: m(p, split_summaries=True).score("First sentence.\nSecond one. Dr. Who ran! Yes?", "Second sentence. First one ran. Dr. No.")
        yield "sentences only", lambda p, m=make: m(p, ["rougeLsum"], split_summaries=True).score("First sentence. Second\none.", "Second one. First sentence.")
        yield "sentences, none", lambda p, m=make: m(p, split_summaries=True).score("", "a")
        yield "named", lambda p, m=make: m(p).score(prediction=FOX, target=LOG)
        yield "words", lambda p, s=stem: p.tokenizers.DefaultTokenizer(s).tokenize(FOX + LOG)
        for t in texts:
            yield f"words of {t!r:.40}", lambda p, s=stem, t=t: p.tokenizers.DefaultTokenizer(s).tokenize(t)
            yield f"tokenize {t!r:.40}", lambda p, s=stem, t=t: p.tokenize.tokenize(t, PorterStemmer() if s else None)

        def changed(p, s=stem):
            scorer = p.scorer.RougeScorer(["rouge1"], use_stemmer=s)
            first = scorer.score(FOX, LOG)
            scorer.rouge_types.append("rougeLsum")
            second = scorer.score(FOX, LOG)
            scorer.rouge_types = ["rouge2"]
            return first, second, scorer.score(FOX, LOG)

        yield "types changed on the way", changed
        yield "pickled", lambda p, m=make: pickle.loads(pickle.dumps(m(p))).score(FOX, LOG)
        yield "copied after use", lambda p, m=make: (lambda s: (s.score("a", "a"), copy.deepcopy(s).score(FOX, LOG)))(m(p))
    for name, words in {
        "split": lambda t: t.split(), "letters": list, "numbers": lambda t: [len(w) for w in t.split()], "tuple": lambda t: tuple(t.split()), "no list": lambda t: t,
        "nothing": lambda t: [], "None": lambda t: None, "lists": lambda t: [[w] for w in t.split()], "nan": lambda t: [float("nan")] * 3, "iterator": lambda t: iter(t.split()),
        "ints and floats": lambda t: [1, 1.0, True, 2], "empty words": lambda t: ["", "a", ""],
    }.items():
        for types in (ALL, ["rougeL"], ["rougeLsum"], ["rouge2"]):

            def custom(p, words=words, y=types):
                calls = []

                class T(p.tokenizers.Tokenizer):
                    def tokenize(self, text):
                        calls.append(text)
                        return words(text)

                return p.scorer.RougeScorer(y, tokenizer=T()).score(FOX, LOG), calls

            yield f"tokenizer {name} {types}", custom
    yield "tokenizer without tokenize", lambda p: p.tokenizers.Tokenizer()

    def derived(p):
        class Loud(p.scorer.RougeScorer):
            def score(self, target, prediction):
                return super().score(target + " more", prediction)

        return Loud(ALL).score_multi([FOX, LOG], LOG)

    yield "a derived scorer", derived

    class Shouting(str):
        def lower(self):
            return "something else"

    def batch(p, targets, predictions, types=ALL, threads=3):
        s = p.scorer.RougeScorer(types, use_stemmer=True)
        if hasattr(s, "score_batch"):
            return s.score_batch(targets, predictions, threads=threads), gc.isenabled()
        return [s.score(t, q) for t, q in zip(targets, predictions)], gc.isenabled()

    for n in (0, 1, 2, 47, 1000, 3001):
        many = [" ".join(LOG.split()[: i % 7]) + "\n" * (i % 3) + FOX * (i % 5) for i in range(n)]
        for threads in (1, 2, 7, 24):
            yield f"a batch of {n} on {threads}", lambda p, m=many, k=threads: batch(p, m, m[::-1], threads=k)
    yield "a batch from generators", lambda p: batch(p, [FOX, LOG, ""], (x for x in [LOG, FOX, LOG])) if p.scorer is not rouge_score.rouge_scorer else batch(p, [FOX, LOG, ""], [LOG, FOX, LOG])
    yield "a batch with derived strs", lambda p: batch(p, [np.str_(FOX), LOG], [LOG, Shouting(FOX)])

    def as_on_macos(p):
        there = os.__dict__.pop("sched_getaffinity", None)
        try:
            return batch(p, [FOX] * 200, [LOG] * 200, threads=None)
        finally:
            if there:
                os.sched_getaffinity = there

    yield "a batch on as many threads as there are", lambda p: batch(p, [FOX] * 200, [LOG] * 200, threads=None)
    yield "the same where the system has no affinity", as_on_macos

    def without_collection(p):
        gc.disable()
        try:
            return batch(p, [FOX] * 200, [LOG] * 200)
        finally:
            gc.enable()

    yield "a batch without garbage collection", without_collection
    yield "types made on the way", lambda p: [p.scorer.RougeScorer(["".join(["rou", "ge", x]) for x in "1L"]).score(FOX, LOG) for _ in range(2)]

    def changed(p):
        s, out = p.scorer.RougeScorer(["rouge1", "rougeLsum"]), []
        two = "One is here. Two is there."
        for split in (False, True, False):
            s._split_summaries = split
            out += [s.score(two, "Two is there. One is here."), s.score(two, two)]
        s._tokenizer = p.tokenizers.DefaultTokenizer(True)
        return out + [s.score("running", "runs"), s.score("running", "runs")]

    yield "settings changed on the way", changed

    # old code for other languages often puts its own parts into the tokenizer instead of giving one
    words = re.compile(r"[^\w]+"), re.compile(r"^\w+$")
    patches = {
        "the scorer's tokenizer": lambda p, s: [(s._tokenizer, "tokenize", lambda t: t.lower().split())],
        "the class": lambda p, s: [(p.tokenizers.DefaultTokenizer, "tokenize", lambda self, t: t.lower().split())],
        "the function": lambda p, s: [(p.tokenize, "tokenize", lambda t, stemmer: t.lower().split())],
        "the patterns": lambda p, s: [(p.tokenize, "NON_ALPHANUM_RE", words[0]), (p.tokenize, "VALID_TOKEN_RE", words[1])],
        "the first pattern": lambda p, s: [(p.tokenize, "NON_ALPHANUM_RE", re.compile("[^a-z]+"))],
        "the second pattern": lambda p, s: [(p.tokenize, "SPACES_RE", re.compile("[ e]+"))],
        "the third pattern": lambda p, s: [(p.tokenize, "VALID_TOKEN_RE", re.compile("^[a-m]+"))],
        "another stemmer": lambda p, s: [(s._tokenizer, "_stemmer", Cutter())],
        "no stemmer": lambda p, s: [(s._tokenizer, "_stemmer", None)],
    }
    texts = [(FOX, LOG), ("Привет, мир 7", "Привет всем 7"), ("running dogs", "runs dog")]

    def patched(p, patch, stem):
        s = p.scorer.RougeScorer(ALL, use_stemmer=stem)
        every = lambda: [[s.score(*t) for t in texts], [s._tokenizer.tokenize(t[0]) for t in texts],
                         s.score_batch(*zip(*texts)) if hasattr(s, "score_batch") else [s.score(*t) for t in texts]]
        out, before = [every()], []
        for at, name, new in patch(p, s):
            before.append((at, name, vars(at).get(name)))
            setattr(at, name, new)
        try:
            out.append(every())
        finally:
            for at, name, old in before:
                if old is None and name == "tokenize":
                    delattr(at, name)
                else:
                    setattr(at, name, old)
        return out + [every()]

    for name, patch in patches.items():
        for stem in (False, True):
            yield f"replaced: {name}, {stem}", lambda p, f=patch, s=stem: patched(p, f, s)

    for word in ("running", "run", "ies", "a", "", "Running", "caféing", "приветствие", "x-rays"):
        yield f"the stem of {word}", lambda p, w=word: p.tokenizers.DefaultTokenizer(True)._stemmer.stem(w)

    def hashes(p, types):
        for x in p.scorer.RougeScorer(types).score(FOX, LOG).values():
            same = p.scoring.Score(*x)
            yield hash(x) == hash(same) == hash(tuple(x)), x in {same}, same in {x: 1}, x == same, type(x) is type(same), gc.is_tracked(x)

    yield "scores in sets", lambda p: [*hashes(p, ALL)]
    yield "scores of nothing in sets", lambda p: [hash(x) == hash((0, 0, 0)) for x in p.scorer.RougeScorer(ALL).score("", "").values()]
    yield "a derived str", lambda p: p.scorer.RougeScorer(["rouge1", "rougeL"]).score(Shouting(FOX), LOG)

    def aggregate(p, rows, seed=7, make=None, **k):
        np.random.seed(seed)
        a = p.scoring.BootstrapAggregator(**k)
        for r in rows:
            a.add_scores({n: (make or p.scoring.Score)(*v) for n, v in r.items()})
        return a.aggregate(), np.random.randint(0, 1 << 30, 5).tolist()

    r = np.random.RandomState(3)
    for n in (1, 2, 3, 7, 8, 9, 100, 129, 1000, 2500):
        rows = [{"rouge1": r.rand(3).tolist(), "rougeL": r.rand(3).tolist()} for _ in range(n)]
        for k in ({}, {"n_samples": 10}, {"confidence_interval": 0.5, "n_samples": 300}, {"confidence_interval": 1}, {"confidence_interval": 0}):
            yield f"aggregate {n} {k}", lambda p, rows=rows, k=k: aggregate(p, rows, **k)
    yield "aggregate nothing", lambda p: aggregate(p, [])
    yield "aggregate ints", lambda p: aggregate(p, [{"a": (0, 0, 0)}, {"a": (0, 0, 0)}])
    yield "aggregate ints and floats", lambda p: aggregate(p, [{"a": (0, 0, 0)}, {"a": (0.5, 0.25, 1.0)}] * 5)
    yield "aggregate float32", lambda p: aggregate(p, [{"a": tuple(np.float32(x) for x in r)} for r in np.random.RandomState(1).rand(50, 3)])
    yield "aggregate other measures", lambda p: aggregate(p, [{"a": x} for x in np.random.RandomState(1).rand(50, 2).tolist()], make=lambda *v: p.scoring.AggregateScore(*v, 1.0))
    yield "aggregate different types", lambda p: aggregate(p, [{"a": (0.1, 0.2, 0.3)}, {"b": (0.1, 0.2, 0.3)}, {"a": (0.3, 0.2, 0.1), "b": (1.0, 1.0, 1.0)}])
    for k in ({"confidence_interval": 1.1}, {"confidence_interval": -0.1}, {"n_samples": 0}, {"n_samples": -3}, {"n_samples": 2.5}):
        yield f"aggregate {k}", lambda p, k=k: aggregate(p, [{"a": (0.1, 0.2, 0.3)}], **k)
    yield "fmeasure", lambda p: [p.scoring.fmeasure(a, b) for a in (0, 0.1, 0.3, 1) for b in (0, 0.0, 0.7, 1)]


def main():
    n, differ = 0, 0
    for name, call in cases():
        got = []
        for p in (rouge_score, bloodrouge):
            try:
                got.append(repr(call(Package(p))))
            except Exception as e:
                # whether the message of an error names six or us does not matter
                # nor does it that Python 3.14 names the key a list was in, which here is a tuple there and none with us
                got.append(f"{type(e).__name__}: " + re.sub(r"^cannot use '\w+' as a dict key \((.*)\)$", r"\1", str(e)))
        n += 1
        if got[0] != got[1]:
            differ += 1
            print(f"{name}\n  rouge-score: {got[0][:300]}\n  bloodrouge:  {got[1][:300]}")
    print(f"{n} calls, {differ} different")
    sys.exit(differ != 0)


if __name__ == "__main__":
    main()
