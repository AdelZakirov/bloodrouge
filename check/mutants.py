"""Do the checks notice a fault? Puts one fault at a time into a copy of the repository and runs a command there.

    python check/mutants.py COPY_DIR COMMAND...    # COMMAND gets the copy's path as its last argument, and must fail;
                                                         # with 3 if the copy does not even build, which does not count
"""
import shutil, subprocess, sys
from pathlib import Path

FAULTS = [
    ("the way back, short sentences: left and up swapped", "core/lcs.blood", "let stops = (~columns[n] | here) & below", "let stops = (columns[n] | here) & below"),
    ("the way back, long sentences: a match is not left behind", "core/lcs.blood", "b.found[k] |= stop & m\n            below = (stop - 1) | stop & ~m", "b.found[k] |= stop & m\n            below = (stop - 1) | stop"),
    ("no carry between blocks", "core/lcs.blood", "            b.carry[j] = over\n            v = sum | v & ~m\n            b.columns", "            b.carry[j] = false\n            v = sum | v & ~m\n            b.columns"),
    ("no carry in the length", "core/lcs.blood", "            w = sum | w & ~m\n            b.carry[j] = over", "            w = sum | w & ~m\n            b.carry[j] = false"),
    ("words counted more often than the prediction has them", "core/scorer.blood", "if s.left[w] > 0 {", "if s.left[w] >= 0 {"),
    ("Kelvin sign not lower-cased", "core/scan.blood", "x84 = has(a, b, 0x84) || x84", "x84 = has(a, b, 0x85) || x84"),
    ("dotted I not lower-cased", "core/scan.blood", "c4 = has(a, b, 0xc4) || c4", "c4 = has(a, b, 0xc5) || c4"),
    ("the last line forgotten", "core/scan.blood", "    if words > last { ends.push(words) }", ""),
    ("no word over the edge of a block", "core/scan.blood", "before = word >> 63", "before = 0"),
    ("the n-gram table forgets its turn", "core/vocabulary.blood", "let some = if slots[at].1 > fresh {", "let some = if slots[at].1 & 0xffffffff != 0 {"),
    ("stems remembered by half the word", "core/vocabulary.blood", "let first = (s.slots[i].0.lo ^ k.lo) | (s.slots[i].0.hi ^ k.hi)", "let first = s.slots[i].0.lo ^ k.lo"),
    ("words of 16 letters cut", "core/stem.blood", "(w.lo >> 1 >> (8 * w.n - 65)", "(w.lo >> (8 * w.n - 64)"),
    ("a y after a y", "core/stem.blood", "if c & (bit >> 1) != 0 { c &= ~bit }", "if ~vowels & (bit >> 1) != 0 { c &= ~bit }"),
    ("a stemming rule left out", "core/stem.blood", 'if has(t, "logi") { return w.rule(1, 2, 0) ?? w }', ""),
    ("an irregular word left out", "core/stem.blood", '"howe", ', ""),
    ("a stemming rule with another bound", "core/stem.blood", "w.rule(k, 0, 1)", "w.rule(k, 0, 0)"),
    ("F1 worked out in another order", "core/score.blood", "2.0 * precision * recall / (precision + recall)", "2.0 / (1.0 / precision + 1.0 / recall)"),
    ("floats where Google has ints", "python/core.c", "int these = empty && s->codes[i] >= 10;", "int these = 0;"),
    ("lone surrogates as question marks", "python/core.c", '"surrogatepass"', '"ignore"'),
    ("another order in a batch", "python/core.c", "b->values + 3 * b->kinds * i, b->results[i]", "b->values + 3 * b->kinds * (i ^ 1), b->results[i]"),
    ("means by the reciprocal", "python/bloodrouge/scoring.py", "sample_mean /= n", "sample_mean *= 1 / n"),
    ("types changed on the way not seen", "python/bloodrouge/rouge_scorer.py", "if key != self._core_key:", "if self._core_key is None:"),
    ("words between two common ones not seen", "core/lcs.blood", "if p != where[n] || p + 1 == next { m } else { 0 }", "m"),
    ("the last word of a sentence not marked", "core/lcs.blood", "{ places[n - 1] |= LAST }", "{}"),
    ("no new column for a new sentence", "core/lcs.blood", "<< 1 >> 33 != 0 { v = std.u64.MAX }", "<< 1 >> 33 != 0 { v = v }"),
    ("no carry from one half of 128 rows to the other", "core/lcs.blood", "w.carrying_add(w & m, over)", "w.carrying_add(w & m, false)"),
    ("more words in a block than there is room for at first", "core/scan.blood", "while k < 24 || k < more {", "while k < 24 {"),
    ("a number taken for that of the type before", "python/core.c", "these == ints && !memcmp(v + k, v + k - 3, sizeof(double))", "these == ints && !memcmp(v + k, v + k - 3, 1)"),
    ("settings changed on the way not seen", "python/core.c", "if (tokenizer != s->tokenizer || split != s->split) return 0;", ""),
    ("other parts in the tokenizer not seen", "python/core.c", "if ((now ? now : Py_None) != p->was) return 0;", ""),
    ("another method of the class not seen", "python/core.c", "return tokenize == s->tokenize;", "return 1;"),
    ("other parts not seen in a batch", "python/bloodrouge/tokenizers.py", "any(at.get(name) is not was for at, name, was in found)", "False"),
    ("other patterns not seen by the tokenizer alone", "python/bloodrouge/tokenizers.py", "all(at.get(name) is was for at, name, was in _ORIGINALS)", "True"),
    ("the tables for a long text kept", "python/core.c", "if (s->core || grown)", "if (s->core)"),
    ("the same in a batch", "python/core.c", "        if (r && grows(t, t + 1)) bloodrouge_close(*core);\n        if (!r || grows(t, t + 1)) *core = 0;", "        if (!r) *core = 0;"),
    ("garbage collection left off", "python/core.c", "if (collecting) PyGC_Enable();", ""),
    ("sentences numbered where the mark of the last word is", "core/lcs.blood", "places[n] = k << 32 | j", "places[n] = k << 40 | j"),
    ("Ctrl-C in a batch not heard", "python/core.c", "PyErr_CheckSignals() < 0", "0"),
    ("a cycle through the scorer not seen", "python/core.c", "Py_VISIT(s->tokenizer);", ""),
    ("the processors counted in a way macOS has not", "python/bloodrouge/rouge_scorer.py", "except AttributeError:", "except KeyError:"),
    ("the last of the highest F1", "python/bloodrouge/rouge_scorer.py", "index = max(range(len(score_dicts)),", "index = max(reversed(range(len(score_dicts))),"),
]


def main():
    copy, command = Path(sys.argv[1]), sys.argv[2:]
    root = Path(__file__).resolve().parents[1]
    missed = 0
    for name, file, old, new in [(None, "README.md", "", "")] + FAULTS:
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(root, copy, ignore=shutil.ignore_patterns(".git", "target", "out"))
        text = (copy / file).read_text()
        if name and text.count(old) < 1:
            sys.exit(f"{name}: no such place in {file}")
        (copy / file).write_text(text.replace(old, new, 1))
        r = subprocess.run([*command, str(copy.resolve())], capture_output=True, text=True)
        if not name:
            if r.returncode:
                sys.exit("the checks fail without a fault:\n" + r.stdout + r.stderr)
            continue
        if r.returncode == 3:
            sys.exit(f"{name}: does not build\n" + r.stdout[-2000:] + r.stderr[-2000:])
        last = (r.stdout.strip().splitlines() or [""])[-1][:110]
        print(("noticed    " if r.returncode else "NOT NOTICED") + f"  {name}: {last}", flush=True)
        missed += r.returncode == 0
    print(f"{len(FAULTS) - missed} of {len(FAULTS)} faults noticed")
    sys.exit(missed != 0)


if __name__ == "__main__":
    main()
