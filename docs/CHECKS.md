# How the scores are checked

The reference is the code of `rouge-score` 0.1.2 and NLTK 3.10.4, run beside ours; scores are compared with `repr`, which
shows every bit of a float and tells `0` from `0.0`. All of these must find no difference at all.

| What | How |
|---|---|
| `check/originals.py` | The original's own tests, unchanged but for the package's name |
| `check/random_pairs.py` | Random pairs: 0 to some 300 words, with and without line breaks, copied parts, odd characters; rouge1 to rouge9, rougeL, rougeLsum, with and without stemming, one by one and in batches |
| `check/random_pairs.py --long` | The same with texts of up to 3,000 words |
| `check/characters.py` | Every code point, lone surrogates too, with and without stemming |
| `check/stems.py` | The stemmer against NLTK's, on word lists and on made-up words |
| `check/edges.py` | 1,018 calls at the corners of the interface: empty texts, wrong types, bytes, ties in `score_multi`, batches of many sizes, settings changed on the way, other functions and patterns put into the default tokenizer, scores as keys, tokenizers that return odd things, pickling, bootstrap intervals from a fixed seed; answers and errors must be equal |
| `check/long_run.py` | Memory, threads, forks, scorers in cycles, Ctrl-C in a batch, a text of more than 8 million lines, what long texts leave behind, wrong arguments |
| `check/old_linux.py` | On an old Linux: each name that the module asks of the C library is in the very file that the module names for it, the module loads, and its scores are right |
| `check/on_old_linux.sh` | `old_linux.py`, `edges.py` and random pairs with the wheel on CentOS 7, which has glibc 2.17, the oldest that the wheel's name allows |
| `blood test` | The fast way against the direct port, in Blood |
| `check/mutants.py` | Puts faults into the code, one at a time; the checks must notice each |

## Last run, 2027-01-01

No difference in any of them:

- random pairs: 120,000 for each of the 11 types, with and without stemming, and 1,000 long ones;
- real texts (`--file`, see `bench/real.py`): the whole test sets of XSum, CNN/DailyMail and PubMed, 29,482 pairs, the same types;
- stems: 272,295 different words from NLTK's and the system's word lists, and 3,000,000 made-up ones;
- 1,114,112 code points; 1,018 calls at the corners; 40 tests of the original;
- `check/long_run.py`: after a warm-up, 900 rounds of everything leave the process no larger; 8 threads on one scorer and 4
  forked processes get the same scores.

Of 41 faults put into the code, the checks notice all 41. The run itself had 40 and noticed 39: the tables of a long text
could be kept unseen. The check was made stricter and one more fault of that kind added, and both are noticed now.

That run was on Linux. Most of these checks, with fewer random pairs and words, also run on GitHub for every change
(`.github/workflows/wheels.yml`): on Linux and on macOS with Apple silicon, with Python 3.10, 3.12 and 3.14, on the very wheels
that are then published.

## 0.1.1, 2027-01-02

0.1.0 did not load on CentOS 7 and Amazon Linux 2: the module looked for `__tls_get_addr` in `libc.so.6`, and only newer
glibc forgives that. Nobody had loaded it on a system that old. `check/old_linux.py` refuses the 0.1.0 wheel, on Ubuntu 20.04
too, where it does load.

The 0.1.1 wheel for Linux passes `check/on_old_linux.sh` with Python 3.12 on CentOS 7 (glibc 2.17), Amazon Linux 2 (2.26),
Ubuntu 20.04 (2.31) and Ubuntu 24.04 (2.39), and `check/long_run.py` on the first two. All the runs listed above were repeated
with it, without any difference, but for the 41 faults: the core and the Python code are those of 0.1.0. On GitHub the check on
CentOS 7 now runs for every change.
