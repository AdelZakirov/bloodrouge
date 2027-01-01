"""Every code point, lone surrogates too, between and around letters: the words must be those of rouge-score.

    python check/characters.py
"""
import sys

from bloodrouge import tokenizers as ours
from rouge_score import tokenizers as google

for stem in (False, True):
    mine, reference = ours.DefaultTokenizer(stem), google.DefaultTokenizer(stem)
    for start in range(0, sys.maxunicode + 1, 512):
        # odd lengths, so that characters fall on every place of a block of 64 bytes
        text = "".join("run%sning %s x%s" % (chr(c), chr(c), chr(c)) + " " * (c % 3) for c in range(start, start + 512))
        if mine.tokenize(text) != reference.tokenize(text):
            for c in range(start, start + 512):
                t = "run%sning %s x%s" % (chr(c), chr(c), chr(c))
                if mine.tokenize(t) != reference.tokenize(t):
                    print("U+%04X" % c, mine.tokenize(t), reference.tokenize(t))
            sys.exit("other words from U+%04X on, stemmer %s" % (start, stem))
print("%d code points, with and without stemming: no difference" % (sys.maxunicode + 1))
