# Derived from `rouge_score` 0.1.2 (https://github.com/google-research/google-research/tree/master/rouge),
# Copyright 2022 The rouge_score Authors, Apache License 2.0. Changed: NLTK is imported only when needed, the default
# tokenizer and its stemmer are native.
"""Tokenizers for `RougeScorer`; derive from `Tokenizer` to write your own."""

import abc

from bloodrouge import _core, tokenize


class Tokenizer(abc.ABC):
    """Base class of tokenizers."""

    @abc.abstractmethod
    def tokenize(self, text):
        raise NotImplementedError("Tokenizer must override tokenize() method")


class DefaultTokenizer(Tokenizer):
    """Lower-cases, splits at all but a-z and 0-9, and stems words of more than 3 letters if asked to."""

    def __init__(self, use_stemmer=False):
        self._stemmer = _Porter() if use_stemmer else None

    def tokenize(self, text):
        if type(text) is str:
            return (_STEMS if self._stemmer else _WORDS).words(text).split()
        return tokenize.tokenize(text, self._stemmer)


class _Porter:
    """NLTK's PorterStemmer for words of a-z and 0-9 of more than 3 letters."""

    def stem(self, word):
        return _STEMS.words(word)[:-1]


_WORDS = _core.Scorer((), b"", False, tuple)
_STEMS = _core.Scorer((), b"", True, tuple)
