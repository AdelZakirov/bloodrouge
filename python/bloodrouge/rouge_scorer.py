# Derived from `rouge_score` 0.1.2 (https://github.com/google-research/google-research/tree/master/rouge),
# Copyright 2022 The rouge_score Authors, Apache License 2.0. Changed: pairs of ordinary texts are scored by the
# native core; this is the way for the rest: other tokenizers, `split_summaries`, bytes. `score_batch` is new.
"""ROUGE-1 to ROUGE-9, ROUGE-L and summary-level ROUGE-L of pairs of texts."""

import array
import collections
import operator
import os
import re

from bloodrouge import _core, scoring, tokenizers
from bloodrouge.tokenize import ensure_str

_CODES = {"rouge%d" % n: n for n in range(1, 10)}
_CODES["rougeL"] = 10
_CODES["rougeLsum"] = 11


class RougeScorer(scoring.BaseScorer):
    """Scores predictions against targets.

    scorer = RougeScorer(["rouge1", "rougeL"], use_stemmer=True)
    scores = scorer.score("The quick brown fox jumps over the lazy dog", "The quick brown dog jumps on the log.")

    Types are `rouge1` to `rouge9`, `rougeL` and `rougeLsum`. `rougeLsum` takes each line for a sentence, or, with
    `split_summaries`, asks `nltk.sent_tokenize`. A `tokenizer` has a method `tokenize`, from a text to a list of words.
    """

    _core = None
    _core_key = None
    _split_summaries = False

    def __init__(self, rouge_types, use_stemmer=False, split_summaries=False, tokenizer=None):
        self.rouge_types = rouge_types
        self._tokenizer = tokenizer if tokenizer else tokenizers.DefaultTokenizer(use_stemmer)
        self._split_summaries = split_summaries

    def __getstate__(self):
        return {k: v for k, v in self.__dict__.items() if k not in ("_core", "_core_key")}

    def _native(self):
        """The native scorer for the settings as they are now, or None if they need the Python way."""
        types = self.rouge_types
        if type(types) is not list and type(types) is not tuple:
            return None
        parts = tokenizers.parts(self._tokenizer)
        if parts is None:
            return None
        key = (tuple(types), self._tokenizer, self._tokenizer._stemmer, self._split_summaries)
        if key != self._core_key:
            self._core_key = key
            self._core = None
            if (
                not self._split_summaries
                and len(types) <= 64
                and all(type(t) is str and t in _CODES for t in types)
            ):
                codes = bytes(_CODES[t] for t in types)
                self._core = _core.Scorer(key[0], codes, self._tokenizer._stemmer is not None, scoring.Score, self._tokenizer, self._split_summaries, parts)
        return self._core

    def score(self, target, prediction):
        """A dict of `Score` by type."""
        native = self._core
        if native is not None:
            scores = native.score(target, prediction, self.rouge_types, self._tokenizer, self._split_summaries)
            if scores is not None:
                return scores
        # the first time, or something is out of the ordinary
        native = self._native()
        if native is not None:
            scores = native.score(_plain(target), _plain(prediction), None, None, None)
            if scores is not None:
                return scores
        return self._score_in_python(target, prediction)

    def score_multi(self, targets, prediction):
        """For each type the score with the target that gives the highest F1, the first one of several."""
        score_dicts = [self.score(t, prediction) for t in targets]
        max_score = {}
        for k in self.rouge_types:
            if not score_dicts:
                raise ValueError("attempt to get argmax of an empty sequence")
            # the first of the highest, as numpy.argmax has it, NaN above all
            index = max(range(len(score_dicts)), key=lambda i: _rank(score_dicts[i][k].fmeasure))
            max_score[k] = score_dicts[index][k]
        return max_score

    def score_batch(self, targets, predictions, threads=None):
        """The same as `[self.score(t, p) for t, p in zip(targets, predictions)]`, on several threads.

        `threads`: how many; by default the environment variable BLOODROUGE_THREADS, else all processors this process
        may use. What needs the Python way is scored one by one.
        """
        for name, texts in (("targets", targets), ("predictions", predictions)):
            if isinstance(texts, (str, bytes)):
                raise TypeError("%s: a list of texts, please, not a single one" % name)
        threads = _threads(threads)
        targets, predictions = tuple(targets), tuple(predictions)
        if len(targets) != len(predictions):
            raise ValueError("%d targets, but %d predictions" % (len(targets), len(predictions)))
        if type(self).score is RougeScorer.score:
            native = self._native()
            if native is not None:
                scores = native.score_batch(targets, predictions, threads)
                if scores is None:
                    scores = native.score_batch(tuple(map(_plain, targets)), tuple(map(_plain, predictions)), threads)
                if scores is not None:
                    return scores
        return [self.score(t, p) for t, p in zip(targets, predictions)]

    def _score_in_python(self, target, prediction):
        if len(self.rouge_types) == 1 and self.rouge_types[0] == "rougeLsum":
            target_tokens = prediction_tokens = None
        else:
            target_tokens = self._tokenizer.tokenize(target)
            prediction_tokens = self._tokenizer.tokenize(prediction)
        result = {}
        for rouge_type in self.rouge_types:
            if rouge_type == "rougeL":
                scores = _score_lcs(target_tokens, prediction_tokens)
            elif rouge_type == "rougeLsum":
                target_sentences = [self._tokenizer.tokenize(s) for s in self._sentences(target)]
                prediction_sentences = [self._tokenizer.tokenize(s) for s in self._sentences(prediction)]
                scores = _summary_level_lcs(target_sentences, prediction_sentences)
            elif re.match(r"rouge[0-9]$", ensure_str(rouge_type)):
                n = int(rouge_type[5:])
                if n <= 0:
                    raise ValueError("rougen requires positive n: %s" % rouge_type)
                scores = _score_ngrams(_create_ngrams(target_tokens, n), _create_ngrams(prediction_tokens, n))
            else:
                raise ValueError("Invalid rouge type: %s" % rouge_type)
            result[rouge_type] = scores
        return result

    def _sentences(self, text):
        if self._split_summaries:
            try:
                import nltk
            except ImportError as e:
                raise ImportError("split_summaries needs NLTK: pip install 'bloodrouge[nltk]'") from e
            sentences = nltk.sent_tokenize(text)
        else:
            sentences = ensure_str(text).split("\n")
        return [x for x in sentences if len(x)]


def _plain(text):
    """A plain str for one of a derived class that is read the same way, such as numpy.str_."""
    t = type(text)
    if t is not str and issubclass(t, str) and t.lower is str.lower and t.split is str.split:
        return str.__str__(text)
    return text


def _threads(threads):
    try:
        threads = 0 if threads is None else operator.index(threads)
    except TypeError:
        raise TypeError("threads: a whole number, please, not %r" % (threads,)) from None
    if not threads:
        set_to = os.environ.get("BLOODROUGE_THREADS") or "0"
        try:
            threads = int(set_to)
        except ValueError:
            raise ValueError("the environment variable BLOODROUGE_THREADS: a whole number, please, not %r" % set_to) from None
    return min(max(threads, 1), 1 << 20) if threads else _processors()


def _processors():
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:  # macOS has no such thing
        return os.cpu_count() or 1


def _rank(x):
    return (x != x, x)


def _create_ngrams(tokens, n):
    """How often each n-gram occurs."""
    return collections.Counter(tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1))


def _score_ngrams(target_ngrams, prediction_ngrams):
    hits = sum(min(count, prediction_ngrams[ngram]) for ngram, count in target_ngrams.items())
    precision = hits / max(sum(prediction_ngrams.values()), 1)
    recall = hits / max(sum(target_ngrams.values()), 1)
    return scoring.Score(precision=precision, recall=recall, fmeasure=scoring.fmeasure(precision, recall))


def _score_lcs(target_tokens, prediction_tokens):
    if not target_tokens or not prediction_tokens:
        return scoring.Score(precision=0, recall=0, fmeasure=0)
    native = _score_numbered(_LCS, [target_tokens], [prediction_tokens])
    if native is not None:
        return native
    length = _lcs_table(target_tokens, prediction_tokens)[-1][-1]
    precision = length / len(prediction_tokens)
    recall = length / len(target_tokens)
    return scoring.Score(precision=precision, recall=recall, fmeasure=scoring.fmeasure(precision, recall))


def _summary_level_lcs(ref_sent, can_sent):
    """Summary-level ROUGE-L of two lists of sentences, each a list of words."""
    m = sum(map(len, ref_sent)) if ref_sent else 0
    n = sum(map(len, can_sent)) if can_sent else 0
    if not m or not n:
        return scoring.Score(precision=0, recall=0, fmeasure=0)
    native = _score_numbered(_LCSUM, ref_sent, can_sent)
    if native is not None:
        return native
    left_r, left_c = collections.Counter(), collections.Counter()
    for s in ref_sent:
        left_r.update(s)
    for s in can_sent:
        left_c.update(s)
    hits = 0
    for r in ref_sent:
        for t in _union_lcs(r, can_sent):
            # no word counts more often than either summary has it
            if left_c[t] > 0 and left_r[t] > 0:
                hits += 1
                left_c[t] -= 1
                left_r[t] -= 1
    recall = hits / m
    precision = hits / n
    return scoring.Score(precision=precision, recall=recall, fmeasure=scoring.fmeasure(precision, recall))


_LCS = _core.Scorer(("",), bytes([10]), False, scoring.Score)
_LCSUM = _core.Scorer(("",), bytes([11]), False, scoring.Score)


def _score_numbered(native, target, prediction):
    """Scores lists of sentences natively by numbers instead of words, or None if a word is not a plain str."""
    numbers = {}
    sides = []
    for sentences in (target, prediction):
        words, ends = array.array("I"), array.array("I")
        for s in sentences:
            if type(s) is not list or not all(type(t) is str for t in s):
                return None
            if sides:
                words.extend([numbers.get(t, 0) for t in s])
            else:
                words.extend([numbers.setdefault(t, len(numbers) + 1) for t in s])
            if s:
                ends.append(len(words))
        sides += [words.tobytes(), ends.tobytes()]
    return native.score_ids(len(numbers), *sides)[""]


def _lcs_table(ref, can):
    """Lengths of the longest common subsequences of all beginnings of `ref` and `can`."""
    table = [[0] * (len(can) + 1) for _ in range(len(ref) + 1)]
    for i in range(1, len(ref) + 1):
        for j in range(1, len(can) + 1):
            if ref[i - 1] == can[j - 1]:
                table[i][j] = table[i - 1][j - 1] + 1
            else:
                table[i][j] = max(table[i - 1][j], table[i][j - 1])
    return table


def _backtrack_norec(t, ref, can):
    """The places in `ref` of one longest common subsequence."""
    i, j, lcs = len(ref), len(can), []
    while i > 0 and j > 0:
        if ref[i - 1] == can[j - 1]:
            lcs.insert(0, i - 1)
            i -= 1
            j -= 1
        elif t[i][j - 1] > t[i - 1][j]:
            j -= 1
        else:
            i -= 1
    return lcs


def _union_lcs(ref, c_list):
    """The words of `ref` that are in the common subsequence with any sentence of `c_list`."""
    return [ref[i] for i in _find_union([lcs_ind(ref, c) for c in c_list])]


def _find_union(lcs_list):
    return sorted(set().union(*lcs_list))


def lcs_ind(ref, can):
    """The places in `ref` of one longest common subsequence."""
    return _backtrack_norec(_lcs_table(ref, can), ref, can)
