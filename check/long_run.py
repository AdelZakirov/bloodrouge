"""Memory and threads: many calls must not make the process grow, threads and forks must not get in each other's way.

    python check/long_run.py
"""
import ctypes, gc, multiprocessing, os, random, signal, sys, threading, time, weakref

from bloodrouge import rouge_scorer

TYPES = ["rouge1", "rouge2", "rouge3", "rougeL", "rougeLsum"]
r = random.Random(1)
TEXTS = ["".join(r.choice(["run", "ning", "s", "dog", "K", "x"]) + r.choice([" ", "", "\n", ", "]) for _ in range(r.randint(0, 400))) for _ in range(400)]
TEXTS += [t + "\ud800" for t in TEXTS[:50]] + ["long" * 20 + " b", "", "a " * 5000]


def size():
    """KiB in use. macOS counts pages that were given back as resident until it needs them, so there it is the footprint."""
    gc.collect()
    if sys.platform == "darwin":
        usage = (ctypes.c_uint64 * 40)()  # struct rusage_info_v0: 16 bytes of uuid, then ri_phys_footprint as the eighth number
        assert ctypes.CDLL(None).proc_pid_rusage(os.getpid(), 0, usage) == 0
        return usage[9] // 1024
    return int(open("/proc/self/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 1024


def everything(scorer):
    return [scorer.score(a, b) for a, b in zip(TEXTS, TEXTS[::-1])]


def grows(name, f):
    """A leak grows with every round; what is set up once, soon or late, does not."""
    for _ in range(300):
        f()
    grown = []
    for _ in range(3):
        before = size()
        for _ in range(300):
            f()
        grown.append(size() - before)
    print(f"{name}: {grown} KiB more after 300 rounds each")
    assert min(grown) < 256


def forked(want):
    scorer = rouge_scorer.RougeScorer(TYPES, use_stemmer=True)
    return repr(scorer.score_batch(TEXTS, TEXTS[::-1], threads=4)) == want


def with_rubbish(scorer):
    def call():
        os.environ["BLOODROUGE_THREADS"] = "many"
        try:
            scorer.score_batch(["a"], ["b"])
        finally:
            del os.environ["BLOODROUGE_THREADS"]

    return call


def main():
    scorer = rouge_scorer.RougeScorer(TYPES, use_stemmer=True)
    want = everything(scorer)
    grows("score", lambda: everything(scorer))
    grows("score_batch", lambda: scorer.score_batch(TEXTS, TEXTS[::-1], threads=4))
    grows("new scorers", lambda: [rouge_scorer.RougeScorer(TYPES, use_stemmer=True).score("a b", "b") for _ in range(20)])

    def one_thread():
        t = threading.Thread(target=lambda: scorer.score(TEXTS[0], TEXTS[1]))
        t.start()
        t.join()

    grows("a new thread for each call", lambda: [one_thread() for _ in range(20)])

    wrong = []

    def many(i):
        for _ in range(10):
            got = everything(scorer) if i % 2 else scorer.score_batch(TEXTS, TEXTS[::-1], threads=3)
            if repr(got) != repr(want):
                wrong.append(i)

    threads = [threading.Thread(target=many, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not wrong
    with multiprocessing.get_context("fork").Pool(4) as pool:
        assert all(pool.map(forked, [repr(want)] * 16))
    print("8 threads on one scorer and 4 forked processes: the same scores")

    # a scorer that its own tokenizer holds
    def in_a_cycle():
        s = rouge_scorer.RougeScorer(["rouge1"])
        s.score("a", "b")
        s._tokenizer.scorer = s
        return weakref.ref(s)

    alive = [in_a_cycle() for _ in range(50)]
    gc.collect()
    assert not any(s() for s in alive)
    print("50 scorers in cycles: all gone")

    # more lines than 23 bits can number, which once gave a wrong rougeLsum
    end = "c q c b q\nb b c b\nc a b q a"
    few, many = (rouge_scorer.RougeScorer(["rougeLsum"]).score("b q q b", "x\n" * n + end)["rougeLsum"].recall for n in (5, 2**23 + 5))
    assert few == many == 1
    print("8,388,616 lines: fine")

    start = time.monotonic()
    scorer.score_batch(TEXTS * 20, TEXTS[::-1] * 20, threads=2)
    times = int(20 * 3 / (time.monotonic() - start)) + 1  # for about three seconds
    targets, predictions = tuple(TEXTS * times), tuple(TEXTS[::-1] * times)
    long = " ".join("w%d" % random.randrange(20000) for _ in range(60000))
    for name, f in ("score_batch", lambda a, b: scorer.score_batch([a], [b])), ("score", scorer.score):
        before = size()
        f(long, long + "\nthe end")
        kept = size() - before
        print(f"{name} of two texts of {len(long)} letters: {kept} KiB kept")
        assert kept < 64 << 10

    for wrong, said in ((lambda: scorer.score_batch("a", ["b"]), "targets: a list"), (lambda: scorer.score_batch(["a"], b"b"), "predictions: a list"),
                        (lambda: scorer.score_batch(["a"], ["b"], threads="4"), "threads: a whole"), (lambda: scorer.score_batch(["a"], ["b"], threads=1.5), "threads: a whole"),
                        (lambda: scorer.score_batch(["a"], ["b", "c"]), "1 targets, but 2"), (with_rubbish(scorer), "BLOODROUGE_THREADS: a whole")):
        try:
            wrong()
            assert False, said
        except (TypeError, ValueError) as e:
            assert said in str(e), e
    for threads in (None, 0, -1, True, 10**30):
        assert scorer.score_batch(["a"], ["b"], threads=threads) == [scorer.score("a", "b")]
    print("wrong arguments: clear messages")

    threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGINT)).start()
    start = time.monotonic()
    try:
        scorer.score_batch(targets, predictions, threads=2)
        assert False, "the batch was over before Ctrl-C"
    except KeyboardInterrupt:
        pass
    assert time.monotonic() - start < 1.5, "Ctrl-C was heard only at the end of the batch"
    print("Ctrl-C in a batch: heard after %.1f s" % (time.monotonic() - start - 0.3))


if __name__ == "__main__":
    main()
