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
| XSum | no | 8.66 | 11.45 | 2.51 | 7.80 | 0.44 | 0.44 | 1.32× | 0.29× | 20× | 5.67× |
| XSum | yes | 14.58 | 18.76 | 7.12 | 13.44 | 1.42 | 0.67 | 1.29× | 0.49× | 22× | 11× |
| CNN/DailyMail | no | 35.77 | 45.02 | 12.62 | 21.67 | 1.69 | 1.69 | 1.26× | 0.35× | 21× | 7.48× |
| CNN/DailyMail | yes | 54.83 | 68.07 | 26.85 | 39.53 | 4.71 | 2.47 | 1.24× | 0.49× | 22× | 11× |
| PubMed | no | 116.81 | 144.39 | 51.54 | 52.91 | 4.93 | 4.96 | 1.24× | 0.44× | 24× | 10× |
| PubMed | yes | 169.78 | 206.96 | 89.25 | 99.90 | 12.53 | 7.01 | 1.22× | 0.53× | 24× | 13× |


## Each type alone

Native, one thread, µs a pair.

| type | set | stemming | direct port, Blood | direct port, Rust | rougers | bloodrouge | Blood against Rust, direct | **bloodrouge against rougers** |
|---|---|---|---|---|---|---|---|---|
| rouge1 | XSum | no | 2.72 | 3.71 | 1.21 | 0.28 | 1.37× | 4.33× |
| rouge1 | XSum | yes | 5.91 | 7.21 | 5.71 | 0.50 | 1.22× | 11× |
| rouge1 | CNN/DailyMail | no | 6.97 | 10.76 | 3.73 | 0.73 | 1.54× | 5.14× |
| rouge1 | CNN/DailyMail | yes | 16.24 | 21.01 | 17.25 | 1.42 | 1.29× | 12× |
| rouge1 | PubMed | no | 16.20 | 23.09 | 9.32 | 1.81 | 1.42× | 5.15× |
| rouge1 | PubMed | yes | 40.28 | 50.10 | 44.23 | 3.74 | 1.24× | 12× |
| rouge2 | XSum | no | 2.81 | 4.37 | 1.27 | 0.31 | 1.56× | 4.16× |
| rouge2 | XSum | yes | 6.03 | 7.87 | 5.81 | 0.53 | 1.31× | 11× |
| rouge2 | CNN/DailyMail | no | 7.70 | 13.01 | 3.97 | 0.84 | 1.69× | 4.74× |
| rouge2 | CNN/DailyMail | yes | 17.00 | 23.76 | 17.54 | 1.55 | 1.40× | 11× |
| rouge2 | PubMed | no | 19.50 | 31.98 | 10.19 | 2.23 | 1.64× | 4.57× |
| rouge2 | PubMed | yes | 43.72 | 58.63 | 45.03 | 4.15 | 1.34× | 11× |
| rougeL | XSum | no | 2.12 | 2.55 | 1.32 | 0.26 | 1.21× | 5.07× |
| rougeL | XSum | yes | 5.39 | 5.77 | 5.84 | 0.48 | 1.07× | 12× |
| rougeL | CNN/DailyMail | no | 9.29 | 11.67 | 4.11 | 0.72 | 1.26× | 5.67× |
| rougeL | CNN/DailyMail | yes | 19.20 | 22.09 | 17.68 | 1.42 | 1.15× | 12× |
| rougeL | PubMed | no | 32.39 | 42.74 | 10.36 | 2.04 | 1.32× | 5.08× |
| rougeL | PubMed | yes | 58.76 | 71.43 | 45.42 | 3.98 | 1.22× | 11× |
| rougeLsum | XSum | no | 3.37 | 3.74 | 2.07 | 0.26 | 1.11× | 7.89× |
| rougeLsum | XSum | yes | 6.70 | 7.41 | 6.59 | 0.48 | 1.11× | 14× |
| rougeLsum | CNN/DailyMail | no | 17.37 | 18.19 | 11.12 | 1.18 | draw | 9.42× |
| rougeLsum | CNN/DailyMail | yes | 27.89 | 30.23 | 25.19 | 1.93 | 1.08× | 13× |
| rougeLsum | PubMed | no | 62.22 | 65.05 | 48.09 | 3.67 | draw | 13× |
| rougeLsum | PubMed | yes | 91.41 | 97.79 | 85.34 | 5.49 | 1.07× | 16× |


## Through Python

`score` in a loop on one thread, µs a pair, all four types.

| set | stemming | rouge-score | rapidrouge | rouge-score-rs | bloodrouge | against rouge-score | against rapidrouge | **against rouge-score-rs** |
|---|---|---|---|---|---|---|---|---|
| XSum | no | 155.30 | 31.83 | 3.83 | 0.87 | 178× | 37× | 4.40× |
| XSum | yes | 477.41 | 44.92 | 8.24 | 1.13 | 422× | 40× | 7.29× |
| CNN/DailyMail | no | 769.18 | 110.79 | 14.68 | 2.20 | 350× | 50× | 6.67× |
| CNN/DailyMail | yes | 1668.23 | 141.68 | 28.70 | 3.07 | 544× | 46× | 9.35× |
| PubMed | no | 4770.65 | 253.67 | 54.38 | 5.46 | 874× | 46× | 9.97× |
| PubMed | yes | 7273.81 | 330.95 | 90.32 | 7.60 | 957× | 44× | 12× |


Only rouge1, rouge2 and rougeL without stemming, which is all that rouge-rust has.

| set | rouge-rust | rouge-score-rs | bloodrouge | against rouge-rust | against rouge-score-rs |
|---|---|---|---|---|---|
| XSum | 3.22 | 2.59 | 0.78 | 4.12× | 3.31× |
| CNN/DailyMail | 15.44 | 6.22 | 1.52 | 10× | 4.09× |
| PubMed | 61.93 | 13.75 | 3.49 | 18× | 3.94× |


`score_batch` of 20,000 pairs, µs a pair, by threads. One thread makes the Python objects of the answer, in both packages.

| set | stemming | rouge-score-rs, 1 | bloodrouge, 1 | 1 | rouge-score-rs, 8 | bloodrouge, 8 | 8 | rouge-score-rs, 24 | bloodrouge, 24 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|
| XSum | no | 3.84 | 0.88 | 4.36× | 1.32 | 0.37 | 3.53× | 1.21 | 0.38 | 3.17× |
| XSum | yes | 8.53 | 1.18 | 7.25× | 1.92 | 0.40 | 4.75× | 1.51 | 0.44 | 3.43× |
| CNN/DailyMail | no | 14.79 | 2.28 | 6.49× | 2.87 | 0.50 | 5.75× | 2.10 | 0.50 | 4.17× |
| CNN/DailyMail | yes | 28.62 | 3.12 | 9.16× | 4.67 | 0.60 | 7.84× | 3.04 | 0.84 | 3.61× |
| PubMed | no | 54.67 | 5.44 | 10× | 8.08 | 0.86 | 9.41× | 4.86 | 0.71 | 6.84× |
| PubMed | yes | 90.85 | 7.57 | 12× | 12.55 | 1.18 | 11× | 7.64 | 0.95 | 8.02× |


`BootstrapAggregator` on 2,000 scores of four types, 1,000 samples, ms.

| rouge-score | rouge-score-rs | bloodrouge | against rouge-score-rs |
|---|---|---|---|
| 178.3 | 178.4 | 31.8 | 5.61× |


rougeLsum of two texts of 20,000 words: what the process grows by, and the time. Texts of this length without line breaks are rare.

| texts | rouge-score-rs | bloodrouge |
|---|---|---|
| no line break | 1527 MB, 1142 ms | 4 MB, 5 ms |
| one line break in the prediction | 814 MB, 1128 ms | 30 MB, 15 ms |


Started 2027-01-01 17:10 (native), 2027-01-01 17:25 (each type), 2027-01-01 17:50 (Python); load before the runs 1.1 to 4.67.
