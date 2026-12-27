"""Audit every measurement in Shortlist Lab against the separate image-level run."""
from __future__ import annotations

import argparse
import ast
from contextlib import chdir
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
from tempfile import TemporaryDirectory


NOTES = Path(__file__).resolve().parents[1]/"notebooks"
IMAGE = "8fadd646a2ec119bfe15589695b0e5d3daec917edfb5138dadd04d2c2756b702"
LAB = "f16eb1e31926c8114938e2556eb255f5d9586d120140ea34755ac5b8b965048f"
MANIFEST = "029157970ebd39630ba5dcbf5ac29f87804d879b1ae52d8491f038839368a3f5"
TABLE = "93c14e06fd24af1e645f75f9b1023a3916d859524230d310db2af478741f303f"
METHODS = ("dinov2", "hsv")
TOLERANCE = {"dinov2": 1e-6, "hsv": 1e-12}
RECOVERY = ("brightness", "center", "top_left")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, expected):
    require(path.resolve() == path and path.is_file(), f"Missing or redirected file {path.name}")
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, f"Different bytes in {path.name}")
    return data


def canonical(rows):
    return json.dumps(rows, separators=(",", ":"), allow_nan=False).encode("ascii")


def code(name, pin):
    content = json.loads(checked(NOTES/name, pin))
    return ["".join(c["source"]) for c in content["cells"] if c["cell_type"] == "code"]


def observations():
    # Parse the data literals without running the analysis notebook.
    rows = []
    for cell in code("PawTwin-Shortlist-Lab.ipynb", LAB):
        if cell.startswith("rows.extend("):
            call = ast.parse(cell).body[0].value
            rows.extend(ast.literal_eval(call.args[0]))
    require(len(rows) == 488 and sha256(canonical(rows)).hexdigest() == TABLE, "Wrong observation set")
    return rows


def gather(inputs):
    manifest = checked(NOTES/"inputs.sha256", MANIFEST).decode().splitlines()
    require(len(manifest) == 90, "Expected the image-level input manifest")
    for line in manifest:
        pin, rel = line.split("  ")
        checked(inputs/rel, pin)
    blocks = code("pawtwin_rc5.ipynb", IMAGE)
    require(len(blocks) == 8, "Image notebook structure changed")
    ns = {"__name__": "__main__"}
    rows = []
    batch = []

    def capture(image, species, method):
        # Keep the original ranker intact. Collect its scalar outputs in gallery ID order.
        ranked = rank(image, species, method)
        found = dict(ranked)
        require(len(found) == len(ranked) == 30, "Candidate pool changed")
        values = [found[f"gallery/{species}/{species}{i:02}.jpg"] for i in range(1, 31)]
        batch.append((species, method, values))
        return ranked

    def take(view, species, index, method):
        observed_species, observed_method, values = batch.pop(0)
        require((observed_species, observed_method) == (species, method), "Unexpected batch order")
        rows.append([view, species, index, method, values])

    # Execute only the eight checksum-pinned image cells. The original rank tests remain active.
    previous = os.environ.get("PAWTWIN_INPUT")
    os.environ["PAWTWIN_INPUT"] = str(inputs)
    try:
        with TemporaryDirectory() as tmp, chdir(tmp):
            for j, source in enumerate(blocks):
                if j in (4, 6, 7):
                    ns["rank_one"] = capture
                exec(compile(source, f"image-level-cell-{j+1}", "exec"), ns)
                if j == 3:
                    rank = ns["rank_one"]
                if j == 4:
                    for trial in ns["trials"]:
                        for method in METHODS:
                            take(trial["kind"], trial["species"], int(trial["source"][-6:-4]), method)
                if j in (6, 7):
                    for path in sorted(ns["queries"]):
                        species = ns["assets"][path]["species"]
                        if path.startswith("test/"):
                            index = int(path[-6:-4])
                        else:
                            if j == 7:
                                continue
                            index = 0 if path.endswith("_2.jpg") else -1
                        for method in METHODS:
                            for view in (("original",) if j == 6 else ("crop90", "bright120")):
                                take(view, species, index, method)
                require(not batch, "Extra calls to rank_one")
            report = json.loads(Path("pawtwin-check.json").read_bytes())
    finally:
        if previous is None:
            os.environ.pop("PAWTWIN_INPUT", None)
        else:
            os.environ["PAWTWIN_INPUT"] = previous
    require(all(report[k] for k in ("agrees", "trials_match", "stability_matches")), "Ranking drift")
    return rows, report


def ordered(values):
    return sorted(range(1, 31), key=lambda i: (-values[i-1], i))


def compare(expected, rows):
    require(len(expected) == len(rows) == 488, "Incomplete set of searches")
    maxima = dict.fromkeys(METHODS, 0.0)
    minimum_gaps = dict.fromkeys(METHODS, 2.0)
    changed = dict.fromkeys(METHODS, 0)
    sources = 0
    for ref, actual in zip(expected, rows, strict=True):
        require(ref[:4] == actual[:4], "Wrong query, view or method")
        view, species, source, method, values = actual
        baseline = ref[4]
        require(len(baseline) == len(values) == 30 and
                all(isfinite(v) and -1 <= v <= 1 for v in values), "Check similarities")
        err = [abs(x-y) for x, y in zip(values, baseline, strict=True)]
        maxima[method] = max(maxima[method], max(err))
        changed[method] += sum(d > 0 for d in err)
        ranked, before = ordered(values), ordered(baseline)
        minimum_gaps[method] = min(minimum_gaps[method],
                                   *(baseline[a-1]-baseline[b-1] for a, b in zip(before[:3], before[1:4])))
        require(ranked[:3] == before[:3], f"Top three changed for {actual[:4]}")
        if view in RECOVERY:
            require(ranked.index(source) == before.index(source), "Source rank changed")
            sources += 1
    require(sources == 360, "Expected 180 paired source trials")
    for method in METHODS:
        require(maxima[method] <= TOLERANCE[method],
                f"{method} maximum absolute error {maxima[method]} exceeds {TOLERANCE[method]}")
    table_hash = sha256(canonical(rows)).hexdigest()
    return dict(analysis_sha256=LAB, image_notebook_sha256=IMAGE, input_manifest_sha256=MANIFEST,
                expected_table_sha256=TABLE, rebuilt_table_sha256=table_hash, exact_table=table_hash == TABLE,
                searches=len(rows), scalar_observations=len(rows)*30, exact_top_three_positions=len(rows)*3,
                exact_source_ranks=sources, absolute_tolerance=TOLERANCE, max_absolute_error=maxima,
                changed_scalar_counts=changed, minimum_reference_top_three_adjacent_gap=minimum_gaps)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", required=True, type=Path, help="Parent of the two verified input packages")
    p.add_argument("--output", required=True, type=Path, help="New directory outside this source tree")
    args = p.parse_args()
    inputs, out = args.inputs.resolve(), args.output.absolute()
    require(inputs.is_dir() and out.resolve() == out and not out.exists() and
            not out.is_relative_to(NOTES.parent) and not out.is_relative_to(inputs),
            "Use a fresh output directory outside source and inputs")
    expected = observations()
    rows, report = gather(inputs)
    result = compare(expected, rows)
    result["versions"] = report["versions"]
    for key in ("order_sha256", "trials_sha256", "stability_sha256", "catalog_sha256", "weight_sha256"):
        result[key] = report[key]
    out.mkdir(parents=True)
    with (out/"observations.json").open("xb") as dest:
        dest.write(canonical(rows))
    with (out/"rebuild.json").open("x", encoding="utf8") as dest:
        json.dump(result, dest, sort_keys=True, indent=2)
        dest.write("\n")
    print("All score and rank checks passed. Byte-identical scalar table:", result["exact_table"])


if __name__ == "__main__":
    main()
