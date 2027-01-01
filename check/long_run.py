"""Memory and threads: many calls must not make the process grow, threads and forks must not get in each other's way.

    python check/long_run.py
"""
import gc, multiprocessing, os, random, subprocess, threading

from bloodrouge import rouge_scorer

TYPES = ["rouge1", "rouge2", "rouge3", "rougeL", "rougeLsum"]
r = random.Random(1)
TEXTS = ["".join(r.choice(["run", "ning", "s", "dog", "K", "x"]) + r.choice([" ", "", "\n", ", "]) for _ in range(r.randint(0, 400))) for _ in range(400)]
TEXTS += [t + "\ud800" for t in TEXTS[:50]] + ["long" * 20 + " b", "", "a " * 5000]


def size():
    gc.collect()
    return int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True, check=True).stdout)


def everything(scorer):
    return [scorer.score(a, b) for a, b in zip(TEXTS, TEXTS[::-1])]


def grows(name, f, times):
    for _ in range(times // 4 + 1):
        f()
    before = size()
    for _ in range(times):
        f()
    grown = size() - before
    print(f"{name}: {grown} KiB more after {times} rounds")
    assert grown < 2048


def forked(want):
    scorer = rouge_scorer.RougeScorer(TYPES, use_stemmer=True)
    return repr(scorer.score_batch(TEXTS, TEXTS[::-1], threads=4)) == want


def main():
    scorer = rouge_scorer.RougeScorer(TYPES, use_stemmer=True)
    want = everything(scorer)
    grows("score", lambda: everything(scorer), 100)
    grows("score_batch", lambda: scorer.score_batch(TEXTS, TEXTS[::-1], threads=4), 100)
    grows("new scorers", lambda: [rouge_scorer.RougeScorer(TYPES, use_stemmer=True).score("a b", "b") for _ in range(20)], 100)

    def one_thread():
        t = threading.Thread(target=lambda: scorer.score(TEXTS[0], TEXTS[1]))
        t.start()
        t.join()

    grows("a new thread for each call", lambda: [one_thread() for _ in range(20)], 100)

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


if __name__ == "__main__":
    main()
