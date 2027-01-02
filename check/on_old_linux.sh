#!/bin/bash
# The wheel in dist/ on the oldest Linux that its name allows: CentOS 7, which has glibc 2.17. Called by wheels.yml.
#
#    check/on_old_linux.sh    # needs docker, uv with its own Python 3.12, and NLTK's data `punkt_tab` and `words` in NLTK_DATA (~/nltk_data)
#
# CentOS 7 has no Python 3.10 or later; the one that uv installs runs there. IMAGE names another system, and DOCKER
# takes more options for docker, such as `--network none` with PIP_NO_INDEX and PIP_FIND_LINKS.
set -ex
cd "$(dirname "$0")/.."
IMAGE=${IMAGE:-centos:7@sha256:be65f488b7764ad3638f236b7b515b3678369a5124c47b8d32916d6487418ea4}
PYTHON=$(dirname "$(dirname "$(readlink -f "$(uv python find --managed-python 3.12)")")")
docker run --rm $DOCKER -v "$PYTHON:/python:ro" -v "$PWD:/w:ro" -v "${NLTK_DATA:-$HOME/nltk_data}:/nltk_data:ro" \
  -e NLTK_DATA=/nltk_data -e PYTHONDONTWRITEBYTECODE=1 -e LANG=C.UTF-8 -w /w "$IMAGE" bash -exc '
    /python/bin/python3 -m venv /tmp/venv
    . /tmp/venv/bin/activate
    pip install -q --only-binary numpy,regex rouge-score==0.1.2 nltk==3.10.4
    pip install --no-index --no-deps --find-links dist bloodrouge
    python check/old_linux.py
    python check/edges.py
    python check/random_pairs.py --pairs 2000 --jobs 4 --words /nltk_data/corpora/words/en'
