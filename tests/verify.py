"""Run from a checkout with a released Rook SDK on PATH and the public plugin SDK."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--sdk", required=True, type=Path, help="Extracted plugin SDK prefix")
opts = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
sdk = Path(shutil.which("rook")).resolve().parents[1]
expected = (repo / "tests/expected.txt").read_text(encoding="utf-8")


def run(*args, cwd=repo, error=None):
    print("+", *args, flush=True)
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=1200)
    if (error is None and p.returncode) or (error is not None and
                                             (not p.returncode or error not in p.stderr)):
        raise RuntimeError(f"{args}: {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def compare(*args, **kwargs):
    result = run(*args, **kwargs)
    if result != expected:
        raise AssertionError(f"{args}: {result!r} != {expected!r}")


with tempfile.TemporaryDirectory(prefix="rook-mathx-") as tmp:
    work = Path(tmp)
    os.environ["ROOK_PKG_CACHE"] = str(work / "cache")
    os.environ.pop("ROOK_HOME", None)
    run("rook", "package", "verify", ".", "--offline")
    target = run("rook", "host-target").strip()
    run("rook", "check", "tests/main.rook", "--target", target, "--offline")
    run("rook", "run", "tests/main.rook", "--offline", error="--trust-plugins")

    # Independent CMake build. Only the public SDK header is needed here.
    build = work / "plugin"
    run("cmake", "-S", repo, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        "-DRookPlugin_DIR=" + str(opts.sdk.resolve() / "lib/cmake/RookPlugin"))
    run("cmake", "--build", build, "-j2")
    suffix = ".dll" if target.endswith("cygwin") else ".dylib" if target.endswith("darwin") else ".so"
    plugin = build / ("mathx" + suffix)
    flags = ["--trust-plugins", "--plugin", plugin]
    rbc = work / "demo.rbc"
    run("rook", "build", "tests/main.rook", "--offline", "-o", rbc)
    run("castlevm", rbc, error="missing plugin export")
    run("castlevm", rbc, "--plugin", plugin, error="--trust-plugins")
    compare("castlevm", rbc, *flags)
    run("rook", "emit-c", "tests/main.rook", "--offline", "-o", work / "demo.c")
    cc, cxx = os.environ.get("CC", "cc"), os.environ.get("CXX", "c++")
    run(cc, "-std=c11", "-fexceptions", "-I", sdk / "include", "-c", work / "demo.c",
        "-o", work / "demo.o")
    libraries = ["-ldl"] if target.endswith("linux-gnu") else []
    run(cxx, work / "demo.o", sdk / "lib/libcastle_runtime.a", "-pthread", *libraries,
        "-o", work / "dynamic")
    compare(work / "dynamic", *flags)

    # Exercise a separate application, including package resolution and static C11.
    app = work / "app"
    run("rook", "new", app)
    run("rook", "add", os.path.relpath(repo, app), "--offline", cwd=app)
    main = (repo / "tests/main.rook").read_text(encoding="utf-8")
    (app / "src/main.rook").write_text(main.replace("import lib as ", "import mathx as "), encoding="utf-8")
    run("rook", "install", "--offline", "--frozen", cwd=app)
    approved = ["--trust-plugins", "--offline", "--frozen"]
    compare("rook", "run", *approved, cwd=app)
    run("rook", "build", "--native", *approved, "-o", work / "static", cwd=app)
    compare(work / "static")
    for path in sorted((repo / "tests").glob("*.rook")):
        if path.name == "main.rook":
            continue
        first = path.read_text(encoding="utf-8").splitlines()[0]
        kind, message = first.removeprefix("// ").split(": ", 1)
        if kind == "compile":
            run("rook", "check", path, "--offline", error=message)
        elif kind == "runtime":
            run("rook", "build", path, "--offline", "-o", rbc)
            run("castlevm", rbc, *flags, error=message)
            run("rook", "build", path, "--trust-plugins", "--native", "--offline",
                "-o", work / "bad")
            run(work / "bad", error=message)
        else:
            raise AssertionError(first)
    print(f"mathx {target}: external RBC, dynamic C11, packaged VM and static C11 passed")
