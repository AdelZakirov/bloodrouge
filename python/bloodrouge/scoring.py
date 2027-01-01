# Derived from `rouge_score` 0.1.2 (https://github.com/google-research/google-research/tree/master/rouge),
# Copyright 2022 The rouge_score Authors, Apache License 2.0. Changed: NumPy is imported only when needed; random
# samples are drawn many at once, and a native function adds them up.
"""Scores, and confidence intervals for many of them."""

import abc
import collections
from typing import Dict

from bloodrouge import _core


class Score(collections.namedtuple("Score", ["precision", "recall", "fmeasure"])):
    """Precision, recall and F1."""


class BaseScorer(metaclass=abc.ABCMeta):
    """Base class of scorers."""

    @abc.abstractmethod
    def score(self, target: str, prediction: str) -> Dict[str, Score]:
        """A dict of scores by their types."""


class AggregateScore(collections.namedtuple("AggregateScore", ["low", "mid", "high"])):
    """The bounds of a confidence interval, and the median between them."""


class BootstrapAggregator:
    """Confidence intervals of mean scores by bootstrap resampling.

    Draws from NumPy's global random state the same numbers in the same order as `rouge_score`, so after the same
    `numpy.random.seed` the intervals are the same.
    """

    def __init__(self, confidence_interval=0.95, n_samples=1000):
        if confidence_interval < 0 or confidence_interval > 1:
            raise ValueError("confidence_interval must be in range [0, 1]")
        if n_samples <= 0:
            raise ValueError("n_samples must be positive")
        self._n_samples = n_samples
        self._confidence_interval = confidence_interval
        self._scores = collections.defaultdict(list)

    def add_scores(self, scores):
        """Adds a dict of scores by their types."""
        for score_type, score in scores.items():
            self._scores[score_type].append(score)

    def aggregate(self):
        """A dict of `AggregateScore` by score type."""
        import numpy as np

        result = {}
        for score_type, scores in self._scores.items():
            percentiles = self._bootstrap_resample(np.vstack(tuple(scores)))
            low, mid, high = (scores[0].__class__(*percentiles[j, :]) for j in range(3))
            result[score_type] = AggregateScore(low=low, mid=mid, high=high)
        return result

    def _bootstrap_resample(self, matrix):
        import numpy as np

        n = matrix.shape[0]
        sample_mean = np.zeros((self._n_samples, matrix.shape[1]))
        if matrix.dtype == np.float64 and matrix.shape[1] == 3 and isinstance(self._n_samples, int):
            rows = np.ascontiguousarray(matrix)
            # as many samples at a time as make a million numbers
            step = max(1, 1_000_000 // n)
            for i in range(0, self._n_samples, step):
                sums = sample_mean[i : i + step]
                # the numbers that as many calls of numpy.random.choice would draw
                chosen = np.random.randint(0, n, size=(len(sums), n), dtype=np.int64)
                _core.resample(rows.ctypes.data, chosen.ctypes.data, n, sums.ctypes.data, len(sums))
            sample_mean /= n
        else:
            for i in range(self._n_samples):
                sample = matrix[np.random.choice(np.arange(n), size=n), :]
                sample_mean[i, :] = np.mean(sample, axis=0)
        percentile_delta = (1 - self._confidence_interval) / 2
        q = 100 * np.array([percentile_delta, 0.5, 1 - percentile_delta])
        return np.percentile(sample_mean, q, axis=0)


def fmeasure(precision, recall):
    """The harmonic mean of the two."""
    if precision + recall > 0:
        return 2 * precision * recall / (precision + recall)
    return 0.0
