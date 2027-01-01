"""Runs the tests of Google's rouge-score, as they are but for the name of the package, on bloodrouge.

    python check/originals.py DIR    # google-research/rouge, which has the tests and their `testdata`
"""
import re, subprocess, sys, tempfile
from pathlib import Path

source = Path(sys.argv[1])
bad = 0
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "testdata").symlink_to(source.resolve() / "testdata")
    for name in ("test_util", "rouge_scorer_test", "scoring_test", "tokenize_test", "tokenizers_test"):
        text = (source / f"{name}.py").read_text()
        text = text.replace("from rouge_score import test_util", "import test_util")
        (Path(tmp) / f"{name}.py").write_text(re.sub(r"\brouge_score\b(?= import)", "bloodrouge", text))
        if name != "test_util":
            r = subprocess.run([sys.executable, f"{tmp}/{name}.py"], capture_output=True, text=True)
            print(name, r.stderr.strip().splitlines()[-3:])
            bad += r.returncode != 0
sys.exit(bad)
