# How the measurements are made

Written on 2027-01-01, before the first comparison. Later changes are listed at the end with their reason.

## Who is compared

| | Version | How it is called |
|---|---|---|
| rouge-score | 0.1.2 (PyPI), with NLTK 3.10.4 | Python: `RougeScorer.score` in a loop. The reference for every number |
| rougers | 0.2.2, commit 4c35139 | native: `RougeScorer::score` of the crate; Python: `rouge-score-rs` 0.2.2, `score` and `score_batch` |
| direct port, Blood | this repository, `core/direct.blood` | native: the original's algorithms step by step, lists of strings, hash maps, full tables |
| direct port, Rust | this repository, `bench/rust/src/direct.rs` | the same program written in Rust by the same author: what the language alone makes |
| BloodROUGE | this repository | native; Python later |
| rapidrouge 0.3.1, rouge-rust 0.1.12 | PyPI | Python only, and only for the types they have |

Every optimisation is a variant of its own, so that a table can tell what the language gives and what the algorithm
gives.

Rust programs are built with the release profile rougers ships (thin LTO, one codegen unit), several times: for any
x86-64 (as on PyPI), for x86-64-v3 (what Blood builds for by default), for x86-64-v3 with mimalloc instead of
glibc's allocator, and others listed below. **The fastest of them, in each cell, is the rival.**

## Data

Before the three real test sets that rougers used were downloaded (see the changes below), the texts were made up
(`bench/synth.py`, fixed seed): words drawn by their frequency in the manual pages of the machine, with capitals and punctuation,
2,000 pairs a set, in the lengths of rougers' `BENCHMARKS.md`:

| set | words in a reference | sentences | words in a prediction | sentences |
|---|---|---|---|---|
| cnn | 54.7 | 4 | 75.8 | 3 |
| xsum | 20.9 | 1 | 19.9 | 1 |
| pubmed | 205.0 | 8 | 150.4 | 5 |

A prediction takes a part of its phrases from its reference, so that there is something to match. Sentences are joined with a newline.
Made-up texts are not summaries: tables from them say so.

## The native comparison

- Machine: i7-13700 (8 fast cores with 2 threads each, 8 slow ones), 125 GB, Linux 6.8, governor `powersave` with turbo on.
- All programs run in the same container (bubblewrap, no network, Ubuntu 24.04 user space), from memory.
- One thread, pinned to CPU 4, a fast core. Each run holds a lock, so that nothing else is measured on the machine at the
  same time, and waits until the load average is below 3.
- A program reads the pairs, scores all of them once to warm up, then in 7 rounds. Its time is the median round,
  divided by the number of pairs. Programs take turns; the whole turn is repeated 5 times, and the median is kept.
- Measured: text in, scores out. The result for a pair is an owned list with precision, recall and F1 of each type asked for.
- Types: `rouge1`, `rouge2`, `rougeL`, `rougeLsum` together, as in rougers' own benchmark, with and without stemming; and each type alone.
- State kept between pairs (a scorer's buffers, a cache of stems) is allowed if the public API has it too, and is a variant of its own.

## Through Python

Python 3.12, one thread: the same pairs, `score` in a loop, building the dictionaries included. `score_batch` with 1, 8 and 24 threads.

## What counts

- A difference below 5% is a draw.
- A run counts only if the bits of every score are those of rouge-score 0.1.2.
- Everything is published, lost cells included.

## Changes after the rules were written

- 2027-01-01, before any run that counts: the Rust direct port got a fourth build, with a faster hash function, so that
  the comparison of the two languages is not one of two hash functions.
- 2027-01-01, before any run that counts: BloodROUGE is measured twice. `fast` is what the package does; `cold` does not
  remember stems from one pair to the next, as rougers does not either. Without stemming the two are the same.
- 2027-01-01, the first run was thrown away after one row: the clock of a resting core needs some tens of milliseconds to
  rise, and the fast programs were done before that, so they looked slower than they are. Now a program warms up for at
  least half a second, and a round is as many passes over the set as last 50 ms. The machine itself is rarely below a
  load of 3 (a desktop in use), so a run now waits for a load below 5; 24 threads leave room for that.
- 2027-01-01, before any run that counts: a step between the two ends, `bits`: the direct port with nothing changed but
  the longest common subsequences.
- 2027-01-01: a run of some rows between 12:27 and 12:33 was thrown away: another benchmark ran on the same core at the
  same time.
- 2027-01-01: real texts, before any run that counts. They replace the made-up ones in all tables;
  `bench/synth.py` stays for those who do not want to download 105 MB.
- 2027-01-01: everything measured before 13:25 was thrown away for the same reason: another benchmark had
  half of the core. Since then all benchmarks on the machine take one lock.
- 2027-01-01, after the first complete results: a second round of work on what was lost or won least. Changed since then:
  - `direct`, in Blood and in Rust alike: a row of the table of common subsequences is made as it is filled, instead of a whole
    table of zeros first. Both gain by it; it is still the original's algorithm, cell by cell.
  - `fast`: the table of words asks one question a word that is easy to guess instead of two that are not; pairs of words have a
    smaller table of their own; on the way to rougeLsum the words that a sentence of the reference has not are left out; stems
    are remembered in twice as many places, two for a word; long references take 128 rows at a time.
  - Python: the objects of a batch are made while other threads still score, and with the garbage collector paused; one call
    into C for `score`.
  All tables were measured anew, rivals included.
- 2027-01-01, written before the third run: the direct port still lost to Rust on PubMed's rougeLsum, and we wanted to know
  why. Every change below was tried in both languages, and each direct port has the form that was fastest in it:
  - in both: the table of common subsequences is one piece of memory instead of a list of rows, as full as before and filled
    cell by cell; hash maps and sets are made as large as they will be;
  - in Blood only: where the letters of a word are (in the `str` itself or elsewhere) is found out once a word instead of at each
    comparison. Rust's `String` has no such question, and got 2 to 5% slower with the same lists of slices, so it keeps the strings;
  - in Blood only: a row is worked out in a buffer of its own and then appended; in Rust the row is written in place, which is
    faster there; in Rust only: the way back keeps the start of its row, which gained nothing in Blood.
  - Builds: the direct port in Blood may use mimalloc too, as the Rust programs may; both Rust programs get one build more, with
    full LTO and without unwinding. As before the fastest build counts.
  - `score_batch`: helper threads are started as they are needed, for on short texts 24 threads were slower than 8.
- 2027-01-01, written before the fourth run, after a review of the whole project:
  - rouge-score and rapidrouge are now measured on all 2,000 pairs through Python. Until then it was the first 400, and this
    was written nowhere; bloodrouge is 2 to 16% faster on those, so its lead came out a little too small.
  - The scores of the runs of single types are compared with rouge-score's too, not only those of the four types together.
  - `score_batch` keeps the tables of the scorer instead of making new ones at each call, and starts helpers only if there
    is enough left to do: batches of a few dozen pairs were slower than `score` in a loop.
  - rouge-score-rs is the wheel from PyPI, built for any x86-64. What a build for newer processors gives it is in the
    native tables, where the fastest build counts.
  - The run that began at 18:40 was stopped and does not count: a hunt for bugs had run out of memory beside it, and it found
    two bugs. Scores are now made by `tuple.__new__` (Python 3.14 found no score in a set before), and each call asks whether
    the default tokenizer still has its own parts. Tried before the run: 0.03 µs a pair more in a batch and 0.12 in a loop.
