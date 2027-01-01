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
| `check/edges.py` | 958 calls at the corners of the interface: empty texts, wrong types, bytes, ties in `score_multi`, tokenizers that return odd things, pickling, bootstrap intervals from a fixed seed; answers and errors must be equal |
| `blood test` | The fast way against the direct port, in Blood |
| `check/mutants.py` | Puts faults into the code, one at a time; the checks must notice each |

<!-- results -->
