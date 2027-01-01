#!/bin/bash
# The checks, smaller than in docs/CHECKS.md, with one version of Python on the wheel in dist/. Called by wheels.yml.
set -ex
"python$1" -m venv "venv$1"
. "venv$1/bin/activate"
pip install -q rouge-score==0.1.2 nltk==3.10.4 absl-py
# this build, and never one of the same version from PyPI
pip install --no-index --no-deps --find-links dist bloodrouge
python -m nltk.downloader -q punkt_tab words
words=~/nltk_data/corpora/words/en
python check/edges.py
python check/random_pairs.py --pairs 5000 --jobs 4 --words $words
python check/random_pairs.py --pairs 100 --long --jobs 4 --words $words
python check/stems.py --jobs 4 --random 200000 $words
python check/characters.py
python check/long_run.py
python check/originals.py google-research/rouge
