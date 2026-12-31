"""Run from a checkout with a released Rook SDK on PATH and the public plugin SDK."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import tarfile

parser = argparse.ArgumentParser()
parser.add_argument("--sdk", required=True, type=Path, help="Extracted plugin SDK prefix")
parser.add_argument("--dist", type=Path, help="Archive the tested libraries here")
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


def binary(path):
    path = Path(path)
    if os.name == "nt":
        exe = Path(str(path) + ".exe")
        if exe.exists():
            return exe
    return path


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
    suffix = ".dll" if "windows" in target else ".dylib" if target.endswith("darwin") else ".so"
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
    if "windows" in target:
        libraries += ["-lws2_32", "-lbcrypt", "-lcrypt32"]
    run(cxx, work / "demo.o", sdk / "lib/libcastle_runtime.a", "-pthread", *libraries,
        "-o", work / "dynamic")
    compare(binary(work / "dynamic"), *flags)

    # Independently build the static SDK entry and test it in emitted C11.
    linked = work / "linked"
    run("cmake", "-S", repo, "-B", linked, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        "-DROOK_LINK_STATIC=ON", "-DRookPlugin_DIR=" + str(opts.sdk.resolve() / "lib/cmake/RookPlugin"))
    run("cmake", "--build", linked, "-j2")
    archive = linked / "mathx.a"
    run("rook", "stage-plugins", "tests/main.rook", "--target", target,
        "--trust-plugins", "--offline", "-o", work / "stage")
    run(cc, "-std=c11", "-fexceptions", "-DROOK_STATIC_PLUGINS", "-I", sdk / "include",
        "-I", work / "stage", "-c", work / "demo.c", "-o", work / "linked.o")
    run(cxx, work / "linked.o", archive, sdk / "lib/libcastle_runtime.a", "-pthread",
        *libraries, "-o", work / "direct")
    compare(binary(work / "direct"))

    # Exercise a separate application, including package resolution and static C11.
    app = work / "app"
    run("rook", "new", app)
    run("rook", "add", repo, "--offline", cwd=app)
    main = (repo / "tests/main.rook").read_text(encoding="utf-8")
    (app / "src/main.rook").write_text(main.replace("import lib as ", "import mathx as "), encoding="utf-8")
    run("rook", "install", "--offline", "--frozen", cwd=app)
    approved = ["--trust-plugins", "--offline", "--frozen"]
    compare("rook", "run", *approved, cwd=app)
    run("rook", "build", "--native", *approved, "-o", work / "static", cwd=app)
    compare(binary(work / "static"))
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
            run(binary(work / "bad"), error=message)
        else:
            raise AssertionError(first)
    if opts.dist:
        opts.dist.mkdir(parents=True, exist_ok=True)
        label = f"rook-mathx-1.0.0-{target}"
        with tarfile.open(opts.dist / (label + ".tar.gz"), "w:gz") as tar:
            for file in (plugin, archive, repo / "LICENSE", repo / "README.md",
                         repo / "rook.json", repo / "src/lib.rook", repo / "tests/main.rook"):
                relative = file.relative_to(repo) if repo in file.parents else Path("lib") / file.name
                tar.add(file, arcname=str(Path(label) / relative))
    print(f"mathx {target}: external RBC, dynamic C11, packaged VM and static C11 passed")
