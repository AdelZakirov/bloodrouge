# Results

Made by `bench/tables.py` from `results/`; the rules are in [MEASURING.md](MEASURING.md). i7-13700, one fast core where not said
otherwise. The texts are real: 2,000 pairs from each of the three test sets that rougers was measured on, chosen and cut by its
rule (`bench/real.py`; words in the reference and the prediction: XSum 21 and 20, CNN/DailyMail 55 and 76, PubMed 205 and 150).
Its own published times are from another machine. Of each rival the fastest build counts. Every score of every native run had
the bits of rouge-score's.

## What the language gives and what the algorithms give

Native programs, one thread, µs a pair for rouge1, rouge2, rougeL and rougeLsum together; less is better.

| set | stemming | direct port, Blood | direct port, Rust | rougers | + bit-parallel LCS | + word numbers, SIMD, new stemmer | + stems remembered = bloodrouge | Blood against Rust, direct | direct port against rougers | bloodrouge against the direct port | **bloodrouge against rougers** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| XSum | no | 10.15 | 13.06 | 2.50 | 7.75 | 0.53 | 0.54 | 1.29× | 0.25× | 19× | 4.68× |
| XSum | yes | 16.46 | 20.11 | 7.27 | 13.72 | 1.51 | 0.91 | 1.22× | 0.44× | 18× | 7.95× |
| CNN/DailyMail | no | 47.33 | 54.18 | 12.59 | 21.95 | 2.68 | 2.69 | 1.14× | 0.27× | 18× | 4.68× |
| CNN/DailyMail | yes | 68.40 | 76.21 | 27.72 | 41.07 | 5.59 | 3.72 | 1.11× | 0.41× | 18× | 7.46× |
| PubMed | no | 194.23 | 194.10 | 51.64 | 54.13 | 8.47 | 8.50 | draw | 0.27× | 23× | 6.08× |
| PubMed | yes | 252.82 | 253.21 | 90.83 | 104.71 | 15.70 | 10.96 | draw | 0.36× | 23× | 8.28× |


## Each type alone

Native, one thread, µs a pair.

| type | set | stemming | direct port, Blood | direct port, Rust | rougers | bloodrouge | Blood against Rust, direct | **bloodrouge against rougers** |
|---|---|---|---|---|---|---|---|---|
| rouge1 | XSum | no | 2.70 | 3.89 | 1.22 | 0.35 | 1.44× | 3.47× |
| rouge1 | XSum | yes | 6.07 | 7.31 | 5.51 | 0.69 | 1.20× | 7.97× |
| rouge1 | CNN/DailyMail | no | 6.93 | 10.96 | 3.71 | 1.24 | 1.58× | 3.00× |
| rouge1 | CNN/DailyMail | yes | 16.56 | 21.19 | 16.82 | 2.20 | 1.28× | 7.63× |
| rouge1 | PubMed | no | 16.19 | 23.79 | 9.18 | 3.35 | 1.47× | 2.74× |
| rouge1 | PubMed | yes | 41.12 | 49.82 | 44.77 | 5.66 | 1.21× | 7.91× |
| rouge2 | XSum | no | 2.80 | 4.46 | 1.29 | 0.39 | 1.59× | 3.30× |
| rouge2 | XSum | yes | 6.16 | 7.88 | 5.55 | 0.74 | 1.28× | 7.45× |
| rouge2 | CNN/DailyMail | no | 7.62 | 13.28 | 3.95 | 1.50 | 1.74× | 2.63× |
| rouge2 | CNN/DailyMail | yes | 17.26 | 23.56 | 17.07 | 2.47 | 1.36× | 6.91× |
| rouge2 | PubMed | no | 19.48 | 32.24 | 10.06 | 4.45 | 1.65× | 2.26× |
| rouge2 | PubMed | yes | 44.43 | 58.28 | 44.58 | 6.77 | 1.31× | 6.58× |
| rougeL | XSum | no | 2.60 | 3.02 | 1.32 | 0.33 | 1.16× | 3.95× |
| rougeL | XSum | yes | 6.05 | 6.38 | 5.64 | 0.68 | 1.05× | 8.31× |
| rougeL | CNN/DailyMail | no | 15.09 | 14.94 | 4.08 | 1.23 | draw | 3.32× |
| rougeL | CNN/DailyMail | yes | 25.51 | 25.37 | 17.22 | 2.19 | draw | 7.87× |
| rougeL | PubMed | no | 68.73 | 64.90 | 10.17 | 3.70 | 0.94× | 2.75× |
| rougeL | PubMed | yes | 97.40 | 93.55 | 47.55 | 5.99 | draw | 7.94× |
| rougeLsum | XSum | no | 4.06 | 4.95 | 2.05 | 0.34 | 1.22× | 6.12× |
| rougeLsum | XSum | yes | 7.62 | 8.47 | 6.86 | 0.67 | 1.11× | 10× |
| rougeLsum | CNN/DailyMail | no | 23.17 | 24.55 | 11.04 | 2.01 | 1.06× | 5.48× |
| rougeLsum | CNN/DailyMail | yes | 34.48 | 36.07 | 25.82 | 2.98 | draw | 8.65× |
| rougeLsum | PubMed | no | 100.83 | 93.25 | 48.17 | 6.26 | 0.92× | 7.69× |
| rougeLsum | PubMed | yes | 132.92 | 124.63 | 86.62 | 8.66 | 0.94× | 10× |


## Through Python

`score` in a loop on one thread, µs a pair, all four types.

| set | stemming | rouge-score | rapidrouge | rouge-score-rs | bloodrouge | against rouge-score | against rapidrouge | **against rouge-score-rs** |
|---|---|---|---|---|---|---|---|---|
| XSum | no | 155.28 | 31.82 | 3.80 | 1.19 | 131× | 27× | 3.20× |
| XSum | yes | 482.07 | 44.91 | 8.24 | 1.60 | 301× | 28× | 5.14× |
| CNN/DailyMail | no | 769.96 | 111.07 | 14.67 | 3.54 | 218× | 31× | 4.14× |
| CNN/DailyMail | yes | 1672.88 | 141.83 | 28.72 | 4.53 | 369× | 31× | 6.34× |
| PubMed | no | 4779.86 | 253.22 | 54.46 | 9.39 | 509× | 27× | 5.80× |
| PubMed | yes | 7302.33 | 329.92 | 90.11 | 11.98 | 609× | 28× | 7.52× |


Only rouge1, rouge2 and rougeL without stemming, which is all that rouge-rust has.

| set | rouge-rust | rouge-score-rs | bloodrouge | against rouge-rust | against rouge-score-rs |
|---|---|---|---|---|---|
| XSum | 3.22 | 2.60 | 1.09 | 2.96× | 2.39× |
| CNN/DailyMail | 15.43 | 6.20 | 2.41 | 6.39× | 2.57× |
| PubMed | 62.07 | 13.71 | 6.04 | 10× | 2.27× |


`score_batch` of 20,000 pairs, µs a pair, by threads. One thread makes the Python objects of the answer, in both packages.

| set | stemming | rouge-score-rs, 1 | bloodrouge, 1 | 1 | rouge-score-rs, 8 | bloodrouge, 8 | 8 | rouge-score-rs, 24 | bloodrouge, 24 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|
| XSum | no | 3.83 | 1.22 | 3.14× | 1.34 | 0.70 | 1.92× | 1.20 | 0.70 | 1.70× |
| XSum | yes | 8.54 | 1.62 | 5.26× | 1.92 | 0.79 | 2.44× | 1.52 | 0.84 | 1.81× |
| CNN/DailyMail | no | 14.81 | 3.44 | 4.30× | 2.92 | 1.00 | 2.91× | 2.09 | 0.89 | 2.33× |
| CNN/DailyMail | yes | 28.62 | 4.52 | 6.33× | 4.62 | 1.19 | 3.87× | 3.08 | 1.00 | 3.10× |
| PubMed | no | 54.67 | 9.36 | 5.84× | 8.09 | 1.81 | 4.48× | 4.86 | 1.26 | 3.84× |
| PubMed | yes | 91.23 | 11.73 | 7.78× | 12.62 | 2.15 | 5.87× | 8.81 | 1.48 | 5.95× |


`BootstrapAggregator` on 2,000 scores of four types, 1,000 samples, ms.

| rouge-score | rouge-score-rs | bloodrouge | against rouge-score-rs |
|---|---|---|---|
| 179.9 | 178.4 | 31.2 | 5.71× |


rougeLsum of two texts of 20,000 words: what the process grows by, and the time. Texts of this length without line breaks are rare.

| texts | rouge-score-rs | bloodrouge |
|---|---|---|
| no line break | 1527 MB, 1153 ms | 2 MB, 6 ms |
| one line break in the prediction | 814 MB, 1122 ms | 27 MB, 14 ms |


Started 2027-01-01 13:23 (native), 2027-01-01 13:34 (each type), 2027-01-01 13:47 (Python); load before the runs 1.09 to 6.21.
