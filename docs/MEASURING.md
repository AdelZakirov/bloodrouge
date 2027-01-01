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

Rust programs are built with the release profile rougers ships (thin LTO, one codegen unit), three times: for any
x86-64 (as on PyPI), for x86-64-v3 (what Blood builds for by default), and for x86-64-v3 with mimalloc instead of
glibc's allocator. **The fastest of the three, in each cell, is the rival.**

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
- One thread, pinned to CPU 4, a fast core. Each run holds the lock shared with the other project that measures on
  this machine, and waits until the load average is below 3.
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
- 2027-01-01: a run of some rows between 12:27 and 12:33 was thrown away: the other project's benchmark ran on the same core
  at the same time, without the lock.
- 2027-01-01: the owner agreed to the real texts, before any run that counts. They replace the made-up ones in all tables;
  `bench/synth.py` stays for those who do not want to download 105 MB.
- 2027-01-01: everything measured before 13:25 was thrown away for the same reason as above: the other project's runs did not
  take the lock, and both programs had half of one core each. Since then both projects take one lock.
- 2027-01-01, after the first complete results: the owner asked to win where we lost or won least. Changed since then:
  - `direct`, in Blood and in Rust alike: a row of the table of common subsequences is made as it is filled, instead of a whole
    table of zeros first. Both gain by it; it is still the original's algorithm, cell by cell.
  - `fast`: the table of words asks one question a word that is easy to guess instead of two that are not; pairs of words have a
    smaller table of their own; on the way to rougeLsum the words that a sentence of the reference has not are left out; stems
    are remembered in twice as many places, two for a word; long references take 128 rows at a time.
  - Python: the objects of a batch are made while other threads still score, and with the garbage collector paused; one call
    into C for `score`.
  All tables were measured anew, rivals included.
