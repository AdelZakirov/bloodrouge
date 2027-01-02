"""Does the module load where glibc is as old as the wheel's name says? To be run on such a system, with bloodrouge installed there.

    python check/old_linux.py

First every name that the module asks of the C library is looked up in the very file that the module names for it. Loading
alone does not tell: a name listed under another library is found on a new glibc, and on an old one if that library happens to come later.
"""
import importlib.util, platform, struct, sys
from pathlib import Path


def names(path):
    """What an ELF file takes from others, as (name, version, file), and what it has, as (name, version)."""
    b = Path(path).read_bytes()
    at, size, count = struct.unpack_from("<Q", b, 40)[0], *struct.unpack_from("<2H", b, 58)
    sections = {}  # by type: offset, length, offset of the strings
    headers = [struct.unpack_from("<2I4Q2I", b, at + i * size) for i in range(count)]
    for h in headers:
        sections[h[1]] = h[4], h[5], headers[h[6]][4]
    text = lambda strings, i: b[strings + i : b.index(0, strings + i)].decode()
    needed, defined = {}, {}
    if 0x6FFFFFFE in sections:  # the versions needed, file by file
        at, _, strings = sections[0x6FFFFFFE]
        while True:
            _, n, file, one, following = struct.unpack_from("<2H3I", b, at)
            one += at
            for _ in range(n):
                _, _, index, version, step = struct.unpack_from("<I2H2I", b, one)
                needed[index] = text(strings, version), text(strings, file)
                one += step
            if not following:
                break
            at += following
    if 0x6FFFFFFD in sections:  # the versions defined
        at, _, strings = sections[0x6FFFFFFD]
        while True:
            _, _, index, _, _, first, following = struct.unpack_from("<4H3I", b, at)
            defined[index] = text(strings, struct.unpack_from("<I", b, at + first)[0])
            if not following:
                break
            at += following
    taken, has = set(), set()
    symbols, length, strings = sections[11]
    for i in range(1, length // 24):
        name, _, _, section = struct.unpack_from("<I2BH", b, symbols + 24 * i)
        version = struct.unpack_from("<H", b, sections[0x6FFFFFFF][0] + 2 * i)[0] & 0x7FFF
        if section == 0 and version in needed:
            taken.add((text(strings, name), *needed[version]))
        elif section and version in defined:
            has.add((text(strings, name), defined[version]))
    return taken, has


def library(file):
    """Where the system has a part of the C library: beside libc itself."""
    libc = next(line.split()[-1] for line in open("/proc/self/maps") if "/libc-" in line or "/libc.so" in line)
    return Path(libc).parent / file


def main():
    print(*platform.libc_ver(), "Python", platform.python_version())
    if tuple(map(int, platform.libc_ver()[1].split("."))) < (2, 34):  # from then on most of these files are empty and libc has all
        module = Path(importlib.util.find_spec("bloodrouge").origin).parent / "_core.abi3.so"
        taken, _ = names(module)
        has = {file: names(library(file))[1] for file in {t[2] for t in taken}}
        missing = [t for t in sorted(taken) if t[:2] not in has[t[2]]]
        if missing or not taken:
            sys.exit(f"not in the library that the module names: {missing}")
        print(f"{len(taken)} names, each in its library")

    from bloodrouge import rouge_scorer

    scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeLsum"], use_stemmer=True)
    pair = "The quick brown fox jumps over the lazy dog.", "The quick brown dog jumps on the log."
    scores = scorer.score(*pair)
    assert repr(scores["rouge1"]) == "Score(precision=0.75, recall=0.6666666666666666, fmeasure=0.7058823529411765)", scores
    assert scorer.score_batch([pair[0]] * 1000, [pair[1]] * 1000, threads=4) == [scores] * 1000
    print("the scores are right")


if __name__ == "__main__":
    main()
