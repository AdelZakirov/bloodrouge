"""ROUGE with the scores of Google's `rouge-score`, to the last bit, computed by a native core written in Blood.

    from bloodrouge import rouge_scorer  # was: from rouge_score import rouge_scorer
"""

from bloodrouge.rouge_scorer import RougeScorer
from bloodrouge.scoring import AggregateScore, BootstrapAggregator, Score

__version__ = "0.1.1"
__all__ = ["AggregateScore", "BootstrapAggregator", "RougeScorer", "Score"]
