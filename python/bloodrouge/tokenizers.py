# Derived from `rouge_score` 0.1.2 (https://github.com/google-research/google-research/tree/master/rouge),
# Copyright 2022 The rouge_score Authors, Apache License 2.0. Changed: NLTK is imported only when needed, the default
# tokenizer and its stemmer are native.
"""Tokenizers for `RougeScorer`; derive from `Tokenizer` to write your own."""

import abc
import re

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
        if type(text) is str and all(at.get(name) is was for at, name, was in _ORIGINALS):
            if self._stemmer is None:
                return _WORDS.words(text).split()
            if type(self._stemmer) is _Porter:
                return _STEMS.words(text).split()
        return tokenize.tokenize(text, self._stemmer)


class _Porter:
    """NLTK's PorterStemmer: a native one for the words that the default tokenizer finds, NLTK's own for all others."""

    def stem(self, word):
        if type(word) is str and len(word) > 3 and _ORDINARY(word):
            return _STEMS.words(word)[:-1]
        try:
            from nltk.stem.porter import PorterStemmer
        except ImportError as e:
            raise ImportError("stemming words with other letters than a-z needs NLTK: pip install 'bloodrouge[nltk]'") from e
        return PorterStemmer().stem(word)


_ORDINARY = re.compile("[a-z0-9]+").fullmatch


def parts(tokenizer):
    """What makes a `DefaultTokenizer` do as the core does: (dict, name, value) for each part, None for what must not be
    there. None instead of all that if something has been replaced, as old code does for other languages."""
    if type(tokenizer) is not DefaultTokenizer or type(tokenizer._stemmer) not in (type(None), _Porter):
        return None
    own = vars(tokenizer)
    found = (*_ORIGINALS, (own, "tokenize", None), (own, "_stemmer", tokenizer._stemmer))
    if DefaultTokenizer.tokenize is not _TOKENIZE or any(at.get(name) is not was for at, name, was in found):
        return None
    return found


_TOKENIZE = DefaultTokenizer.tokenize
_ORIGINALS = tuple((vars(tokenize), k, getattr(tokenize, k)) for k in ("tokenize", "NON_ALPHANUM_RE", "SPACES_RE", "VALID_TOKEN_RE"))
_WORDS = _core.Scorer((), b"", False, tuple)
_STEMS = _core.Scorer((), b"", True, tuple)
