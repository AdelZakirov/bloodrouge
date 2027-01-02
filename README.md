# bloodrouge

A fast replacement for Google's [`rouge-score`](https://pypi.org/project/rouge-score/). It returns the same ROUGE scores
to the last bit, and on real summaries it is about 160 to 950 times as fast. You change one import.

```
pip install bloodrouge
```

```python
from bloodrouge import rouge_scorer  # was: from rouge_score import rouge_scorer

scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeLsum"], use_stemmer=True)
scores = scorer.score("The quick brown fox jumps over the lazy dog.", "The quick brown dog jumps on the log.")
scores["rouge1"]  # Score(precision=0.75, recall=0.6666666666666666, fmeasure=0.7058823529411765)
```

For a whole test set there is one new method, which scores the pairs on several threads and returns the same list as
calling `score` in a loop:

```python
scores = scorer.score_batch(targets, predictions, threads=8)
```

## Speed

Microseconds for one pair of texts, scored for rouge1, rouge2, rougeL and rougeLsum from Python on one thread. With
stemming in brackets.

| | rouge-score | rapidrouge | rouge-score-rs | bloodrouge |
|---|---|---|---|---|
| XSum | 155 (479) | 32.5 (43.5) | 3.79 (8.46) | **0.97 (1.26)** |
| CNN/DailyMail | 949 (1946) | 124 (160) | 14.7 (28.8) | **2.35 (3.22)** |
| PubMed | 4879 (7378) | 253 (333) | 54.4 (90.1) | **5.72 (7.74)** |

The texts are 2,000 real pairs from each test set, the processor is an i7-13700. `rouge-score-rs` is the Python package of
the Rust crate `rougers` and the fastest other package we know of: bloodrouge is 3.9 to 12 times as fast here. The others
are measured as PyPI has them, built for any x86-64 processor, while bloodrouge needs one with AVX2.

The lead is smaller in two cases. Without rougeLsum and without stemming it is 2.9 to 3.9 times. With `score_batch` on 24
threads it is 2.9 to 7.6 times, because one thread has to make all the Python objects of the answer. By default
`score_batch` uses every processor; on short texts 8 threads do as well as 24.

`BootstrapAggregator` takes 31 ms for 2,000 scores of four types, where the other two take 178.

[docs/RESULTS.md](docs/RESULTS.md) has all the tables, and [docs/MEASURING.md](docs/MEASURING.md) the rules they were made by.

## Are the scores really the same?

We compare `repr` of the results, which shows every bit of a float, with `rouge-score` 0.1.2 and NLTK 3.10.4. The last run
found no difference in:

- 29,482 real pairs, which are the whole test sets of XSum, CNN/DailyMail and PubMed;
- 121,000 random pairs, made to be awkward;
- all 1,114,112 Unicode code points, and 3.27 million words for the stemmer;
- Google's own 40 tests.

We also put 41 faults into the code, one at a time, and the checks caught each of them. On every change GitHub runs a shorter
version of the checks on Linux and macOS. [docs/CHECKS.md](docs/CHECKS.md) has the details.

The core is written in [Blood](https://blood-lang.org), an early pre-alpha language, so please
[report](https://github.com/AdelZakirov/bloodrouge/issues) any score that differs.

## What works

- `RougeScorer` with `rouge1` to `rouge9`, `rougeL`, `rougeLsum` and `use_stemmer`; `score` and `score_multi`.
- `split_summaries`, after `pip install "bloodrouge[nltk]"`.
- Your own `tokenizer`. Python then finds the words and the core only compares them, so the gain is smaller. The same goes
  for `split_summaries`, for texts given as `bytes`, and for code that replaces parts of the default tokenizer, as some does
  for languages other than English.
- `scoring.BootstrapAggregator`: after the same `numpy.random.seed` you get the same confidence intervals.
- `tokenizers.DefaultTokenizer` and `tokenize.tokenize`.

You need Python 3.10 or later and one of these:

- Linux on x86-64 with glibc 2.17 or later and a processor with AVX2, which most have had since about 2013. On an older
  processor the import fails with an `ImportError` that says so. CentOS 7 and Amazon Linux 2 need bloodrouge 0.1.1, as 0.1.0
  does not load there, and Python 3.13 or older, as NumPy has no wheels for 3.14 on such old systems.
- macOS 15 or later on Apple silicon. The scores are checked there, but we have not measured the speed.

There is no wheel yet for Windows, Intel Macs, Linux on ARM, Alpine or the free-threaded build of Python.

Libraries that import `rouge_score` themselves, such as Hugging Face `evaluate`, go on using it.

A few things differ from `rouge-score`:

- The command-line tools (`rouge.py`, `io.py`, `create_pyrouge_files.py`) are missing.
- A text of 4 GiB or more raises an `OverflowError`.
- A scorer keeps its working memory for the next call, at most some tens of megabytes.
- The message "Using default tokenizer." is not logged.
- The private attribute `_stemmer` of `DefaultTokenizer` is not an NLTK stemmer.

## Why it is fast

Most of the gain comes from better algorithms. We first ported Google's code to Blood step by step. Without the Python layer
that port takes 117 µs for a PubMed pair, the tuned Rust of `rougers` 52, and our finished core 5.

- Longest common subsequences are computed 64 table cells at a time (Hyyrö, 2004). Summary-level ROUGE-L also has to know
  which words are in the subsequence, and when several answers are possible, which one Google's code picks. One bit for each
  cell is enough to find that out.
- Words become numbers. One SIMD pass finds words and lines, and a word of up to 16 letters is compared as two integers.
- The stemmer works out once per word which letters are consonants, one bit for each, and it remembers stems from one text
  to the next.

The bit-wise tables also save memory: `rougeLsum` for two texts of 20,000 words without a line break needs 4 MB, where
`rouge-score-rs` needs 1.5 GB.

## Building

You need Blood 0.0.28, and clang 18 with lld on Linux or Apple's command line tools on a Mac.

```
blood test
python python/make_wheel.py dist
```

## Licence

Apache-2.0. bloodrouge contains ports of `rouge-score` and of NLTK's Porter stemmer, both Apache-2.0; see [NOTICE](NOTICE).
The wheels also contain the runtime of Blood (MIT) and data of Unicode (Unicode License V3).
