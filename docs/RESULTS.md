# Results

Made by `bench/tables.py` from `results/`; the rules are in [MEASURING.md](MEASURING.md). i7-13700, one fast core where not said
otherwise. The texts are real: 2,000 pairs from each of the three test sets that rougers was measured on, chosen and cut by its
rule (`bench/real.py`; words in the reference and the prediction: XSum 21 and 20, CNN/DailyMail 55 and 76, PubMed 205 and 150).
Its own published times are from another machine. Of each rival the fastest build counts. In the first turn of every
cell the scores of every native program and build were compared with those of rouge-score, and had the same bits.

## From the direct port to the package

Native programs, one thread, µs a pair for rouge1, rouge2, rougeL and rougeLsum together; less is better. The two direct ports are ours:
Google's code step by step, a string for each word and hash maps of strings, in Blood and in Rust. They compare these two programs, not
all that can be written in either language: rougers is Rust too, made to be fast, and is faster than both.

| set | stemming | direct port, Blood | direct port, Rust | rougers | + bit-parallel LCS | + word numbers, SIMD, new stemmer | + stems remembered = bloodrouge | Blood against Rust, direct | direct port against rougers | bloodrouge against the direct port | **bloodrouge against rougers** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| XSum | no | 8.64 | 11.46 | 2.51 | 7.75 | 0.44 | 0.44 | 1.33× | 0.29× | 20× | 5.68× |
| XSum | yes | 14.57 | 18.76 | 7.12 | 13.46 | 1.42 | 0.67 | 1.29× | 0.49× | 22× | 11× |
| CNN/DailyMail | no | 35.81 | 44.98 | 12.60 | 21.73 | 1.68 | 1.69 | 1.26× | 0.35× | 21× | 7.45× |
| CNN/DailyMail | yes | 54.80 | 68.25 | 26.89 | 39.47 | 4.70 | 2.49 | 1.25× | 0.49× | 22× | 11× |
| PubMed | no | 116.77 | 144.16 | 51.56 | 52.87 | 4.88 | 4.92 | 1.23× | 0.44× | 24× | 10× |
| PubMed | yes | 169.73 | 206.97 | 89.19 | 99.82 | 12.53 | 6.98 | 1.22× | 0.53× | 24× | 13× |


## Each type alone

Native, one thread, µs a pair.

| type | set | stemming | direct port, Blood | direct port, Rust | rougers | bloodrouge | Blood against Rust, direct | **bloodrouge against rougers** |
|---|---|---|---|---|---|---|---|---|
| rouge1 | XSum | no | 2.71 | 3.72 | 1.21 | 0.28 | 1.37× | 4.36× |
| rouge1 | XSum | yes | 5.91 | 7.20 | 5.71 | 0.50 | 1.22× | 11× |
| rouge1 | CNN/DailyMail | no | 6.97 | 10.41 | 3.73 | 0.73 | 1.49× | 5.13× |
| rouge1 | CNN/DailyMail | yes | 16.23 | 20.97 | 17.22 | 1.42 | 1.29× | 12× |
| rouge1 | PubMed | no | 16.18 | 23.02 | 9.32 | 1.81 | 1.42× | 5.14× |
| rouge1 | PubMed | yes | 40.33 | 49.89 | 44.07 | 3.71 | 1.24× | 12× |
| rouge2 | XSum | no | 2.81 | 4.36 | 1.27 | 0.31 | 1.55× | 4.09× |
| rouge2 | XSum | yes | 6.03 | 7.85 | 5.81 | 0.53 | 1.30× | 11× |
| rouge2 | CNN/DailyMail | no | 7.62 | 13.01 | 3.94 | 0.84 | 1.71× | 4.68× |
| rouge2 | CNN/DailyMail | yes | 16.97 | 23.57 | 17.57 | 1.57 | 1.39× | 11× |
| rouge2 | PubMed | no | 19.50 | 32.09 | 10.17 | 2.28 | 1.65× | 4.45× |
| rouge2 | PubMed | yes | 43.68 | 58.72 | 45.01 | 4.14 | 1.34× | 11× |
| rougeL | XSum | no | 2.12 | 2.53 | 1.32 | 0.26 | 1.20× | 4.99× |
| rougeL | XSum | yes | 5.39 | 5.76 | 5.82 | 0.48 | 1.07× | 12× |
| rougeL | CNN/DailyMail | no | 9.28 | 11.61 | 4.11 | 0.72 | 1.25× | 5.73× |
| rougeL | CNN/DailyMail | yes | 19.18 | 22.04 | 17.70 | 1.43 | 1.15× | 12× |
| rougeL | PubMed | no | 32.42 | 42.79 | 10.32 | 2.02 | 1.32× | 5.10× |
| rougeL | PubMed | yes | 58.66 | 71.09 | 45.46 | 3.97 | 1.21× | 11× |
| rougeLsum | XSum | no | 3.36 | 3.74 | 2.07 | 0.26 | 1.11× | 7.89× |
| rougeLsum | XSum | yes | 6.69 | 7.42 | 6.61 | 0.48 | 1.11× | 14× |
| rougeLsum | CNN/DailyMail | no | 17.37 | 18.21 | 11.14 | 1.19 | draw | 9.38× |
| rougeLsum | CNN/DailyMail | yes | 27.90 | 30.26 | 25.19 | 1.90 | 1.08× | 13× |
| rougeLsum | PubMed | no | 62.21 | 65.14 | 48.13 | 3.48 | draw | 14× |
| rougeLsum | PubMed | yes | 91.38 | 97.76 | 85.36 | 5.47 | 1.07× | 16× |


## Through Python

`score` in a loop on one thread, µs a pair, all four types.

| set | stemming | rouge-score | rapidrouge | rouge-score-rs | bloodrouge | against rouge-score | against rapidrouge | **against rouge-score-rs** |
|---|---|---|---|---|---|---|---|---|
| XSum | no | 155.00 | 32.51 | 3.79 | 0.97 | 160× | 34× | 3.92× |
| XSum | yes | 478.61 | 43.52 | 8.46 | 1.26 | 381× | 35× | 6.74× |
| CNN/DailyMail | no | 949.40 | 124.39 | 14.70 | 2.35 | 405× | 53× | 6.27× |
| CNN/DailyMail | yes | 1945.79 | 160.13 | 28.79 | 3.22 | 604× | 50× | 8.93× |
| PubMed | no | 4878.74 | 253.22 | 54.39 | 5.72 | 852× | 44× | 9.50× |
| PubMed | yes | 7378.23 | 333.33 | 90.13 | 7.74 | 954× | 43× | 12× |


Only rouge1, rouge2 and rougeL without stemming, which is all that rouge-rust has.

| set | rouge-rust | rouge-score-rs | bloodrouge | against rouge-rust | against rouge-score-rs |
|---|---|---|---|---|---|
| XSum | 3.24 | 2.58 | 0.88 | 3.70× | 2.94× |
| CNN/DailyMail | 15.43 | 6.22 | 1.63 | 9.47× | 3.82× |
| PubMed | 60.16 | 13.73 | 3.57 | 17× | 3.85× |


`score_batch` of 20,000 pairs (the 2,000 ten times), µs a pair, by threads. One thread makes the Python objects of the answer, in both packages.

| set | stemming | rouge-score-rs, 1 | bloodrouge, 1 | 1 | rouge-score-rs, 8 | bloodrouge, 8 | 8 | rouge-score-rs, 24 | bloodrouge, 24 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|
| XSum | no | 3.85 | 0.92 | 4.21× | 1.33 | 0.42 | 3.19× | 1.20 | 0.41 | 2.95× |
| XSum | yes | 8.51 | 1.19 | 7.12× | 1.93 | 0.42 | 4.58× | 1.50 | 0.43 | 3.46× |
| CNN/DailyMail | no | 14.80 | 2.28 | 6.48× | 2.88 | 0.52 | 5.54× | 2.09 | 0.55 | 3.82× |
| CNN/DailyMail | yes | 28.68 | 3.16 | 9.08× | 4.62 | 0.61 | 7.61× | 3.11 | 0.67 | 4.64× |
| PubMed | no | 54.64 | 5.49 | 9.95× | 8.05 | 0.86 | 9.36× | 4.84 | 0.75 | 6.45× |
| PubMed | yes | 91.01 | 7.71 | 12× | 12.61 | 1.19 | 11× | 7.39 | 0.98 | 7.57× |


`BootstrapAggregator` on 2,000 scores of four types, 1,000 samples, ms.

| rouge-score | rouge-score-rs | bloodrouge | against rouge-score-rs |
|---|---|---|---|
| 179.4 | 178.2 | 31.2 | 5.71× |


rougeLsum of two texts of 20,000 words: what the process grows by, and the time. Texts of this length without line breaks are rare.

| texts | rouge-score-rs | bloodrouge |
|---|---|---|
| no line break | 1527 MB, 1164 ms | 4 MB, 5 ms |
| one line break in the prediction | 814 MB, 1122 ms | 30 MB, 14 ms |


Started 2027-01-01 19:38 (native), 2027-01-01 20:00 (each type), 2027-01-01 20:26 (Python); load before the runs 1.07 to 5.83.
