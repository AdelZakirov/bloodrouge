# Derived from `rouge_score` 0.1.2 (https://github.com/google-research/google-research/tree/master/rouge),
# Copyright 2022 The rouge_score Authors, Apache License 2.0. Changed: without `six`.
"""Splits a text into words as the original ROUGE did."""

import re

NON_ALPHANUM_PATTERN = r"[^a-z0-9]+"
NON_ALPHANUM_RE = re.compile(NON_ALPHANUM_PATTERN)
SPACES_PATTERN = r"\s+"
SPACES_RE = re.compile(SPACES_PATTERN)
VALID_TOKEN_PATTERN = r"^[a-z0-9]+$"
VALID_TOKEN_RE = re.compile(VALID_TOKEN_PATTERN)


def ensure_str(s):
    if isinstance(s, bytes):
        return s.decode("utf-8")
    if not isinstance(s, str):
        raise TypeError("not expecting type '%s'" % type(s))
    return s


def tokenize(text, stemmer):
    """The words of `text` in lower case; `stemmer` is None or has a method `stem`."""
    text = NON_ALPHANUM_RE.sub(" ", ensure_str(text.lower()))
    tokens = SPACES_RE.split(text)
    if stemmer:
        tokens = [ensure_str(stemmer.stem(x)) if len(x) > 3 else x for x in tokens]
    return [x for x in tokens if VALID_TOKEN_RE.match(x)]
