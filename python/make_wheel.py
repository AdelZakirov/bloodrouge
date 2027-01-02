"""Builds the wheel for this machine, Python 3.10 and later: Linux on x86-64 with glibc 2.17 and later, or macOS on Apple silicon.

    python python/make_wheel.py OUT_DIR

Needs `blood` 0.0.28 and the headers of Python (PYTHON_INCLUDE, if they are not where Python says); on Linux `clang-18` with
lld, or those named by CC and LD; on macOS Apple's command line tools.
"""
import base64, hashlib, os, re, subprocess, sys, sysconfig, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://github.com/AdelZakirov/bloodrouge"
MAC = sys.platform == "darwin"
CC = os.environ.get("CC", "clang" if MAC else "clang-18")
LD = os.environ.get("LD", "/usr/bin/ld.lld")
INCLUDE = os.environ.get("PYTHON_INCLUDE", sysconfig.get_paths()["include"])
BLOOD = Path(os.environ.get("BLOOD_HOME", "/opt/blood"))
MACOS = "15.0"  # the oldest that Blood 0.0.28 names
TAG = f"cp310-abi3-macosx_{MACOS.replace('.', '_')}_arm64" if MAC else "cp310-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64"

# What the core takes from the C library, and since when it is there. The linker gets empty libraries made from this
# list, so that the module asks for nothing newer than glibc 2.17, whatever the machine has that builds it. Each name has to stand
# under the library that has it in glibc 2.17: check/old_linux.py looks.
LIBC = {
    "GLIBC_2.2.5": "__cxa_atexit __cxa_finalize __errno_location _exit _longjmp _setjmp calloc close dprintf environ fcntl free getpagesize "
    "getpid getppid madvise malloc memchr memcmp memmove memset mmap mprotect munmap nanosleep open posix_memalign pthread_self read realloc "
    "sched_yield snprintf strlen syscall write",
    "GLIBC_2.3.2": "__register_atfork",
    "GLIBC_2.14": "memcpy",
    "GLIBC_2.16": "getauxval",
    "GLIBC_2.17": "clock_gettime",
}
LIBS = {
    "libc.so.6": LIBC,
    "ld-linux-x86-64.so.2": {"GLIBC_2.3": "__tls_get_addr"},  # under libc.so.6, where 0.1.0 had it, glibc 2.17 and 2.26 do not load the module
    "libpthread.so.0": {"GLIBC_2.3.2": "pthread_cond_signal pthread_cond_wait", "GLIBC_2.2.5": "pthread_create pthread_join pthread_key_create pthread_mutex_lock pthread_mutex_unlock pthread_setspecific"},
    "libdl.so.2": {"GLIBC_2.2.5": "dlerror dlsym"},
}


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True)


def build(tmp):
    run("blood", "build", "bloodrouge", "--release", "--lto", "thin", "--emit", "staticlib", "--rt-prefix", "bloodrouge",
        "--emit-header", tmp / "bloodrouge.h", "-o", tmp / "core.a")
    return link_mac(tmp) if MAC else link_linux(tmp)


def link_mac(tmp):
    out = tmp / "_core.abi3.so"
    run(CC, "-O2", "-Wall", "-Wextra", "-fvisibility=hidden", f"-mmacosx-version-min={MACOS}", "-bundle", "-undefined", "dynamic_lookup", "-Wl,-dead_strip", "-Wl,-x",
        "-I", tmp, "-I", INCLUDE, ROOT / "python/core.c", tmp / "core.a", "-o", out)
    # `dynamic_lookup` lets any missing name pass, so look: only Python's may be looked up when the module is loaded
    missing = subprocess.run(["nm", "-m", "-u", str(out)], capture_output=True, text=True, check=True).stdout
    unknown = [line for line in missing.splitlines() if "dynamically looked up" in line and not re.search(r" __?Py", line)]
    if unknown:
        sys.exit(f"names that nobody has: {unknown}")
    return out


def link_linux(tmp):
    objects = []
    for c in ("core", "old_glibc"):
        objects.append(tmp / f"{c}.o")
        run(CC, "-O2", "-Wall", "-Wextra", "-fno-builtin-fstat", "-fPIC", "-fvisibility=hidden", "-I", tmp, "-I", INCLUDE, "-c", ROOT / f"python/{c}.c", "-o", objects[-1])
    stubs = []
    for name, versions in LIBS.items():
        source, script, lib = tmp / f"{name}.c", tmp / f"{name}.map", tmp / name
        source.write_text("".join("char environ[8];\n" if s == "environ" else f"void {s}(void) {{}}\n" for v in versions.values() for s in v.split()))
        script.write_text("".join(f"{v} {{ {'; '.join(s.split())}; }};\n" for v, s in versions.items()))
        run(CC, "-shared", "-nostdlib", "-fno-builtin", "-w", f"-fuse-ld={LD}", f"-Wl,-soname,{name}", f"-Wl,--version-script={script}", source, "-o", lib)
        stubs.append(lib)
    out = tmp / "_core.abi3.so"
    run(CC, "-shared", "-nodefaultlibs", f"-fuse-ld={LD}", "-Wl,--gc-sections", "-Wl,--exclude-libs,ALL", "-Wl,-z,nopack-relative-relocs", "-Wl,-s", "-Wl,-z,now",
        "-o", out, *objects, tmp / "core.a", "-lgcc", "-Wl,--as-needed", *stubs)
    needed = subprocess.run(["nm", "-D", "--undefined-only", str(out)], capture_output=True, text=True, check=True).stdout
    unknown = [s for s in re.findall(r" U (\S+)", needed) if "@" not in s and not re.match(r"_?Py", s)]
    if unknown:
        sys.exit(f"not in the list of make_wheel.py: {unknown}")
    return out


def main():
    os.chdir(ROOT)
    out_dir = Path(sys.argv[1])
    version = re.search(r'__version__ = "(.+)"', (ROOT / "python/bloodrouge/__init__.py").read_text())[1]
    info = f"bloodrouge-{version}.dist-info"
    files = {f"bloodrouge/{p.name}": p.read_bytes() for p in sorted((ROOT / "python/bloodrouge").glob("*.py"))}
    with tempfile.TemporaryDirectory() as tmp:
        files["bloodrouge/_core.abi3.so"] = build(Path(tmp)).read_bytes()
    files[f"{info}/METADATA"] = (METADATA.format(version=version, home=HOME) + re.sub(r"\]\((?!http)", f"]({HOME}/blob/v{version}/", (ROOT / "README.md").read_text())).encode()
    files[f"{info}/WHEEL"] = ("Wheel-Version: 1.0\nGenerator: bloodrouge\nRoot-Is-Purelib: false\n" + "".join(f"Tag: cp310-abi3-{p}\n" for p in TAG.split("-")[2].split("."))).encode()
    for name, path in {"LICENSE": ROOT / "LICENSE", "NOTICE": ROOT / "NOTICE", "LICENSE-blood.txt": BLOOD / "LICENSE", "LICENSE-unicode.txt": BLOOD / "UNICODE-LICENSE.txt"}.items():
        files[f"{info}/licenses/{name}"] = path.read_bytes()
    record = "".join(f"{n},sha256={base64.urlsafe_b64encode(hashlib.sha256(b).digest()).rstrip(b'=').decode()},{len(b)}\n" for n, b in files.items())
    files[f"{info}/RECORD"] = (record + f"{info}/RECORD,,\n").encode()
    out_dir.mkdir(parents=True, exist_ok=True)
    wheel = out_dir / f"bloodrouge-{version}-{TAG}.whl"
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            entry = zipfile.ZipInfo(n, (2027, 1, 1, 0, 0, 0))
            entry.external_attr = (0o755 if n.endswith(".so") else 0o644) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, b)
    print(wheel, wheel.stat().st_size)


METADATA = """\
Metadata-Version: 2.4
Name: bloodrouge
Version: {version}
Summary: A fast replacement for Google's rouge-score: the same ROUGE scores to the last bit, one import changed
Author: Adel Zakirov
Project-URL: Source, {home}
Project-URL: Benchmarks, {home}/blob/main/docs/RESULTS.md
License-Expression: Apache-2.0 AND MIT AND Unicode-3.0
License-File: LICENSE
License-File: NOTICE
License-File: LICENSE-blood.txt
License-File: LICENSE-unicode.txt
Requires-Python: >=3.10
Requires-Dist: numpy
Provides-Extra: nltk
Requires-Dist: nltk; extra == "nltk"
Classifier: Operating System :: POSIX :: Linux
Classifier: Operating System :: MacOS :: MacOS X
Classifier: Programming Language :: Python :: 3
Classifier: Topic :: Scientific/Engineering :: Artificial Intelligence
Description-Content-Type: text/markdown

"""

if __name__ == "__main__":
    main()
