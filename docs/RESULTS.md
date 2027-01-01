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
| XSum | no | 9.61 | 12.61 | 2.51 | 7.81 | 0.44 | 0.44 | 1.31× | 0.26× | 22× | 5.71× |
| XSum | yes | 16.20 | 19.61 | 7.41 | 13.79 | 1.42 | 0.67 | 1.21× | 0.46× | 24× | 11× |
| CNN/DailyMail | no | 43.33 | 50.48 | 12.59 | 21.79 | 1.66 | 1.66 | 1.17× | 0.29× | 26× | 7.60× |
| CNN/DailyMail | yes | 64.53 | 72.79 | 27.83 | 40.93 | 4.70 | 2.45 | 1.13× | 0.43× | 26× | 11× |
| PubMed | no | 167.02 | 167.86 | 51.82 | 53.31 | 5.01 | 4.82 | draw | 0.31× | 35× | 11× |
| PubMed | yes | 225.47 | 228.89 | 91.45 | 103.61 | 12.53 | 6.92 | draw | 0.41× | 33× | 13× |


## Each type alone

Native, one thread, µs a pair.

| type | set | stemming | direct port, Blood | direct port, Rust | rougers | bloodrouge | Blood against Rust, direct | **bloodrouge against rougers** |
|---|---|---|---|---|---|---|---|---|
| rouge1 | XSum | no | 2.75 | 3.89 | 1.22 | 0.28 | 1.41× | 4.40× |
| rouge1 | XSum | yes | 6.10 | 7.27 | 5.68 | 0.50 | 1.19× | 11× |
| rouge1 | CNN/DailyMail | no | 7.11 | 10.92 | 3.73 | 0.72 | 1.53× | 5.15× |
| rouge1 | CNN/DailyMail | yes | 16.67 | 21.15 | 17.32 | 1.43 | 1.27× | 12× |
| rouge1 | PubMed | no | 16.30 | 23.70 | 9.23 | 1.80 | 1.45× | 5.12× |
| rouge1 | PubMed | yes | 41.29 | 49.84 | 46.48 | 3.67 | 1.21× | 13× |
| rouge2 | XSum | no | 2.86 | 4.46 | 1.28 | 0.30 | 1.56× | 4.27× |
| rouge2 | XSum | yes | 6.23 | 7.86 | 5.70 | 0.53 | 1.26× | 11× |
| rouge2 | CNN/DailyMail | no | 7.70 | 13.27 | 4.00 | 0.84 | 1.72× | 4.78× |
| rouge2 | CNN/DailyMail | yes | 17.40 | 23.53 | 17.57 | 1.55 | 1.35× | 11× |
| rouge2 | PubMed | no | 19.77 | 32.29 | 10.07 | 2.25 | 1.63× | 4.48× |
| rouge2 | PubMed | yes | 44.95 | 58.42 | 45.75 | 4.17 | 1.30× | 11× |
| rougeL | XSum | no | 2.36 | 2.87 | 1.32 | 0.26 | 1.21× | 5.03× |
| rougeL | XSum | yes | 5.81 | 6.29 | 5.93 | 0.48 | 1.08× | 12× |
| rougeL | CNN/DailyMail | no | 13.14 | 13.16 | 4.10 | 0.73 | draw | 5.62× |
| rougeL | CNN/DailyMail | yes | 23.63 | 24.05 | 18.14 | 1.42 | draw | 13× |
| rougeL | PubMed | no | 54.82 | 52.79 | 10.28 | 2.03 | draw | 5.07× |
| rougeL | PubMed | yes | 83.43 | 83.14 | 47.75 | 3.96 | draw | 12× |
| rougeLsum | XSum | no | 3.81 | 4.75 | 2.06 | 0.26 | 1.25× | 7.92× |
| rougeLsum | XSum | yes | 7.41 | 8.27 | 6.86 | 0.49 | 1.12× | 14× |
| rougeLsum | CNN/DailyMail | no | 20.79 | 22.73 | 11.07 | 1.17 | 1.09× | 9.46× |
| rougeLsum | CNN/DailyMail | yes | 32.17 | 34.12 | 26.09 | 1.89 | 1.06× | 14× |
| rougeLsum | PubMed | no | 87.25 | 80.03 | 48.40 | 3.53 | 0.92× | 14× |
| rougeLsum | PubMed | yes | 119.93 | 111.99 | 86.83 | 5.44 | 0.93× | 16× |


## Through Python

`score` in a loop on one thread, µs a pair, all four types.

| set | stemming | rouge-score | rapidrouge | rouge-score-rs | bloodrouge | against rouge-score | against rapidrouge | **against rouge-score-rs** |
|---|---|---|---|---|---|---|---|---|
| XSum | no | 155.48 | 31.93 | 3.80 | 0.87 | 179× | 37× | 4.37× |
| XSum | yes | 478.85 | 44.94 | 8.23 | 1.14 | 418× | 39× | 7.19× |
| CNN/DailyMail | no | 771.40 | 110.73 | 14.67 | 2.22 | 348× | 50× | 6.62× |
| CNN/DailyMail | yes | 1664.78 | 141.83 | 28.69 | 3.06 | 544× | 46× | 9.37× |
| PubMed | no | 4771.73 | 253.32 | 54.34 | 5.48 | 871× | 46× | 9.92× |
| PubMed | yes | 7281.79 | 330.28 | 90.31 | 7.60 | 958× | 43× | 12× |


Only rouge1, rouge2 and rougeL without stemming, which is all that rouge-rust has.

| set | rouge-rust | rouge-score-rs | bloodrouge | against rouge-rust | against rouge-score-rs |
|---|---|---|---|---|---|
| XSum | 3.21 | 2.59 | 0.78 | 4.10× | 3.31× |
| CNN/DailyMail | 15.43 | 6.21 | 1.53 | 10× | 4.06× |
| PubMed | 61.83 | 13.69 | 3.49 | 18× | 3.93× |


`score_batch` of 20,000 pairs, µs a pair, by threads. One thread makes the Python objects of the answer, in both packages.

| set | stemming | rouge-score-rs, 1 | bloodrouge, 1 | 1 | rouge-score-rs, 8 | bloodrouge, 8 | 8 | rouge-score-rs, 24 | bloodrouge, 24 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|
| XSum | no | 3.84 | 0.89 | 4.30× | 1.33 | 0.38 | 3.49× | 1.28 | 0.45 | 2.85× |
| XSum | yes | 8.51 | 1.21 | 7.06× | 1.91 | 0.44 | 4.39× | 1.53 | 0.48 | 3.18× |
| CNN/DailyMail | no | 14.82 | 2.25 | 6.59× | 3.18 | 0.49 | 6.53× | 2.16 | 0.53 | 4.04× |
| CNN/DailyMail | yes | 28.63 | 3.13 | 9.15× | 4.69 | 0.59 | 7.95× | 3.06 | 0.72 | 4.25× |
| PubMed | no | 54.61 | 5.46 | 10× | 8.06 | 0.85 | 9.50× | 5.97 | 0.71 | 8.37× |
| PubMed | yes | 90.94 | 7.62 | 12× | 14.11 | 1.16 | 12× | 9.36 | 1.14 | 8.20× |


`BootstrapAggregator` on 2,000 scores of four types, 1,000 samples, ms.

| rouge-score | rouge-score-rs | bloodrouge | against rouge-score-rs |
|---|---|---|---|
| 179.1 | 179.2 | 32.0 | 5.60× |


rougeLsum of two texts of 20,000 words: what the process grows by, and the time. Texts of this length without line breaks are rare.

| texts | rouge-score-rs | bloodrouge |
|---|---|---|
| no line break | 1527 MB, 1145 ms | 4 MB, 5 ms |
| one line break in the prediction | 814 MB, 1129 ms | 30 MB, 14 ms |


Started 2027-01-01 15:30 (native), 2027-01-01 15:41 (each type), 2027-01-01 15:55 (Python); load before the runs 1.12 to 5.81.
