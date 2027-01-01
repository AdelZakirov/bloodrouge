# bloodrouge

ROUGE with exactly the scores of Google's [`rouge-score`](https://pypi.org/project/rouge-score/), to the last bit, and
much faster. The core is written in [Blood](https://blood-lang.org). Change one import:

```python
from bloodrouge import rouge_scorer  # was: from rouge_score import rouge_scorer

scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeLsum"], use_stemmer=True)
scores = scorer.score("The quick brown fox jumps over the lazy dog.", "The quick brown dog jumps on the log.")
scores["rouge1"].fmeasure
```

New beside what `rouge-score` has: `scorer.score_batch(targets, predictions, threads=None)`, the same as `score` in a
loop, on several threads.

```
pip install bloodrouge
```

## Numbers

Microseconds a pair through Python, `score` in a loop on one thread of an i7-13700, for rouge1, rouge2, rougeL and rougeLsum
together. The texts are 2,000 real pairs from each test set; `rouge-score-rs` is the Python package of the Rust crate
`rougers`, the fastest we know of. With stemming in brackets.

| | rouge-score | rapidrouge | rouge-score-rs | bloodrouge | against rouge-score-rs |
|---|---|---|---|---|---|
| XSum | 155 (479) | 31.9 (44.9) | 3.80 (8.23) | **0.87 (1.14)** | 4.4× (7.2×) |
| CNN/DailyMail | 771 (1665) | 111 (142) | 14.7 (28.7) | **2.22 (3.06)** | 6.6× (9.4×) |
| PubMed | 4772 (7282) | 253 (330) | 54.3 (90.3) | **5.48 (7.60)** | 9.9× (12×) |

- For one type alone without stemming the gain is smaller, natively 4.3 to 5.6 times for rouge1, rouge2 and rougeL.
- So it is on many threads, where one thread makes the Python objects of the answer: 2.8 to 8.4 times with 24.
  For short texts 8 threads are as good as 24, or better.
- `BootstrapAggregator` takes 32 ms where the others take 179 (2,000 scores of four types).
- rougeLsum of two texts of 20,000 words without a line break: 4 MB of memory instead of 1.5 GB. Such texts are rare.

All tables are in [docs/RESULTS.md](docs/RESULTS.md), the rules of measuring in [docs/MEASURING.md](docs/MEASURING.md).

## What is the same

- `rouge_scorer.RougeScorer` with `rouge1` to `rouge9`, `rougeL` and `rougeLsum`, `use_stemmer`, `split_summaries`
  (needs `pip install bloodrouge[nltk]`) and your own `tokenizer`; `score` and `score_multi`; errors for wrong types.
- `scoring.Score`, `scoring.AggregateScore` and `scoring.BootstrapAggregator`: after the same `numpy.random.seed` the same
  confidence intervals, and NumPy's random state stands where it would have stood.
- `tokenizers.Tokenizer`, `tokenizers.DefaultTokenizer` and `tokenize.tokenize`.

The reference is `rouge-score` 0.1.2 with NLTK 3.10.4. How that is checked is in [docs/CHECKS.md](docs/CHECKS.md).

## What is not

- A text of 4 GiB or more is refused with an `OverflowError`.
- Wheels are for Python 3.10 or later on
  - Linux on x86-64 with AVX2 (processors from about 2013 on) and glibc 2.17 or later; on an older processor the import
    fails with an `ImportError` that says so;
  - macOS 15 or later on Apple silicon. The scores are checked there too; the speed has not been measured.

  Not on Windows, Intel Macs or Linux on ARM.
- Blood is an early pre-alpha language. That is why the checks are as thorough as they are.
- The command-line tools of `rouge-score` (`rouge.py`, `io.py`, `create_pyrouge_files.py`) are not here, and the message
  "Using default tokenizer." is not logged.
- `DefaultTokenizer` has no NLTK stemmer inside: its private attribute `_stemmer` is another object.

With a tokenizer of your own, `split_summaries` or `bytes`, Python finds the words and the core only compares them, so
that the gain is smaller.

## Why it is fast

Most of it is the algorithm, not the language: see the table of steps in [docs/RESULTS.md](docs/RESULTS.md), where the direct
port stands beside each later step, and beside the same direct port in Rust.

- **Longest common subsequences, 64 cells at a time** (Hyyrö, 2004). Summary-level ROUGE-L also needs to know *which*
  words are in the subsequence, and where there are several, the one Google's code picks. One bit for each cell of the
  table is enough to go back the way it does.
- **Words are numbers.** One pass of SIMD finds words and lines; a word of up to 16 letters is compared as two integers.
  The tables are laid out so that the processor seldom guesses wrong whether a word is new.
- **Stemming without loops over letters.** Whether a letter is a consonant is one bit, worked out once a word; stems are
  remembered from one text to the next.

## Building

`python python/make_wheel.py dist` with Blood 0.0.28 and clang 18. `blood test` runs the tests of the core.

## Licence

Apache-2.0. Parts are ports of `rouge-score` and of NLTK's Porter stemmer, both Apache-2.0; see [NOTICE](NOTICE). Wheels
contain the runtime of Blood (MIT) and with it data of Unicode (Unicode License V3).
