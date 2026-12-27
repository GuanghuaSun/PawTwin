"""Execute PawTwin's reviewed notebook in a clean local Python kernel."""
from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic

BOOK = Path(__file__).resolve().parents[1] / "notebooks/pawtwin_rc5.ipynb"
BOOK_SHA = "8fadd646a2ec119bfe15589695b0e5d3daec917edfb5138dadd04d2c2756b702"
CATALOG = "e5f1b7eacbe536b084e778463446484c04f348bdfdf5f27e4bd406bbd7b6cb1c"
WEIGHT = "1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050"
METHODS = ("dinov2", "hsv")
ORDER = "3e3ee514c3e9d54d7acb3edf13c72ee6d793191d6209acc2112b5f5faa89abda"
RECOVERY = "2c7aa58d638562fa44fb532be0c7d9bc7b32fe64c2ce66d3bba70fa760d8e823"
OVERLAP = "a9f2ad9543cd5881f5161d674b671b24839787c205bae66cf0a5ca29e1dd5780"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stable_digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_report(report):
    require(report.get("catalog_sha256") == CATALOG and report.get("weight_sha256") == WEIGHT,
            "Unexpected input version")
    ranks = report["rankings"]
    names = [p for key in sorted(ranks) for m in METHODS for p, _ in ranks[key][m]]
    require(len(ranks) == 24 and len(names) == 144 and report["agrees"] is True
            and sha256("\n".join(names).encode()).hexdigest() == report["order_sha256"] == ORDER,
            "Original-query ranking drift")
    trials = report["trials"]
    require(len(trials) == 180 and report["trials_match"] is True
            and stable_digest(trials) == report["trials_sha256"] == RECOVERY,
            "Source-recovery drift")
    for change in ("brightness", "center", "top_left"):
        for species in ("cat", "dog", "all"):
            for m in METHODS:
                r = [t[m]["rank"] for t in trials if t["kind"] == change and species in (t["species"], "all")]
                measured = dict(n=len(r), first=r.count(1), hit3=sum(x <= 3 for x in r))
                require(measured == report["summary"][change][species][m], "Recovery counts drift")
    rows = report["stability"]
    require(len(rows) == 20 and report["stability_matches"] is True
            and stable_digest(rows) == report["stability_sha256"] == OVERLAP,
            "Stability ranking drift")
    counts = {key: {m: {v: len(set(row[m]["original"]) & set(row[m][v]))
                       for v in ("crop90", "bright120")} for m in METHODS}
              for key, row in rows.items()}
    totals = {m: {v: sum(r[m][v] for r in counts.values()) for v in ("crop90", "bright120")}
              for m in METHODS}
    least = min(counts, key=lambda key: (sum(sum(d.values()) for d in counts[key].values()), key))
    require(counts == report["retained_counts"] and totals == report["totals"]
            and least == report["least_stable"], "Stability counts drift")


def run(inputs, output):
    from jupyter_client import AsyncKernelManager
    import nbformat
    from nbclient import NotebookClient

    inputs = Path(os.path.abspath(inputs))
    output = Path(os.path.abspath(output))
    require(inputs == inputs.resolve() and inputs.is_dir(), "Provide a local input directory")
    require(output == output.resolve() and not output.exists() and not output.is_relative_to(inputs),
            "Choose a fresh output directory outside the inputs")
    source = BOOK.read_bytes()
    require(sha256(source).hexdigest() == BOOK_SHA, "Unexpected notebook bytes. Verify checkout and line endings.")
    book = nbformat.reads(source.decode("utf8"), as_version=4)
    nbformat.validate(book)
    cells = [c for c in book.cells if c.cell_type == "code"]
    require(len(cells) == 8 and all(c.execution_count is None and not c.outputs for c in cells),
            "Expected eight unexecuted cells")
    output.mkdir(parents=True, exist_ok=False)
    begin = monotonic()
    with TemporaryDirectory(prefix="pawtwin-home-") as home:
        # Use this interpreter even if a global kernelspec points to a different installation.
        km = AsyncKernelManager(kernel_name="python3")
        km.kernel_spec.argv = [sys.executable, "-I", "-B", "-m", "ipykernel_launcher", "-f", "{connection_file}"]
        km.kernel_spec.env = {}
        env = dict(PATH=str(Path(sys.executable).parent) + os.pathsep + os.defpath, LANG="C.UTF-8",
                   HOME=home, PAWTWIN_INPUT=str(inputs), OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1",
                   MKL_NUM_THREADS="2", IPYTHONDIR=str(Path(home) / "ipython"))
        client = NotebookClient(book, km=km, timeout=300, allow_errors=False, record_timing=False)
        client.execute(cwd=str(output), env=env, cleanup_kc=True)
        nbformat.validate(book)
        require([c.execution_count for c in cells] == list(range(1, 9)), "Incomplete Run All")
        executed = nbformat.writes(book, version=4)
        require(all(str(p) not in executed for p in (inputs, output, home, BOOK.parent)),
                "Unexpected local path in notebook output")
    report = json.loads((output / "pawtwin-check.json").read_bytes())
    check_report(report)
    versions = report["versions"]
    require(versions["python"] == sys.version.split()[0] and
            all(versions[p] == version(p) for p in ("torch", "numpy", "Pillow")), "Kernel version mismatch")
    result = dict(edition="RC5", notebook_sha256=BOOK_SHA, catalog_sha256=CATALOG,
                  weight_sha256=WEIGHT, versions=versions, nbclient=version("nbclient"),
                  ipykernel=version("ipykernel"), code_cells=len(cells), positions=144,
                  source_queries=len(report["trials"]), order_sha256=ORDER, trials_sha256=RECOVERY,
                  stability_sha256=OVERLAP, retained=report["totals"], kernel_seconds=round(monotonic()-begin, 3))
    (output / "executed.ipynb").write_text(executed, encoding="utf8")
    (output / "run.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Parent of the two verified input folders")
    parser.add_argument("--output", required=True, type=Path, help="New directory for this run only")
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()
