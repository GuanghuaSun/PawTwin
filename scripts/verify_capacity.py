"""Check the notebook's attention scenarios against the actual per-pet ledger."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import fund47

REFERENCE = "b3c24417e79ce21dd04715ce4fa0ad36177f1a7f54497ca99cb21ebb5c1a03d1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exercise():
    """Observe the full-gift limit without reading or recording any real order."""
    with closing(sqlite3.connect(":memory:")) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        fund47.install(db)
        place = db, "sandbox", "cat04", 0
        def view():
            return fund47.view(*place)

        for amount in (500, 1000, 2000):
            offer, = (v for v in view()["options"] if v["gross"] == amount)
            require(offer["net"] == amount * 97 // 100 - 100, "Review fee assumptions")
        for i in range(10):
            choice = next((o for o in view()["options"] if o["gross"] == 2000), None)
            if choice is None:
                break
            fund47.action(*place, "pledge", {"gross": choice["gross"]})
            order = view()["orders"][0]
            require(view()["held"] == 1840 and view()["available"] == i*1840, "Check hold")
            fund47.action(*place, "verify", {"id": order["id"], "net": 1840})
        profile = view()
        count = len(profile["orders"])
        require(count == 2 and profile["net"] == 3680 and profile["remaining"] == 1320, "Review case cap")
        require(profile["options"][-1]["net"] == 1320, "Expected a choice at the exact ceiling")
        fund47.action(*place, "food", {"amount": 1000})
        require(view()["available"] == 2680 and view()["remaining"] == 1320, "Review spending")
        try:
            fund47.action(*place, "pledge", {"gross": 2000})
        except ValueError:
            pass
        else:
            raise ValueError("An extra full gift must be refused")
        return count, profile["net"] // count


def distribution(counts, n, cap):
    """Count all ordered draws by accepted gifts, independently of the notebook."""
    table = {(0, 0): 1}
    for weight in counts:
        nxt = Counter()
        for (i, full), ways in table.items():
            for j in range(n - i + 1):
                # Interleave j draws for this pet among the first i draws.
                nxt[i+j, full + min(cap, j)] += ways * weight**j * comb(i+j, j)
        table = nxt
    result = [table.get((n, hit), 0) for hit in range(n+1)]
    require(sum(result) == sum(counts)**n, "Incomplete distribution")
    return result


def compare():
    cap, net = exercise()
    raw = (ROOT/"tests/reference41.json").read_bytes()
    require(sha256(raw).hexdigest() == REFERENCE, "Review the ranking reference")
    rows = [r for name, r in json.loads(raw).items() if name.startswith("test/")]
    require(len(rows) == 20, "Expected the twenty separate queries")
    traffic = {m: list(Counter(r[m][0][0] for r in rows).values()) for m in ("dinov2", "hsv")}
    traffic.update(uniform=[1]*60, one_case=[1])
    results = {}
    for name, weights in traffic.items():
        hist = distribution(weights, 10, cap)
        numer = sum(i*ways for i, ways in enumerate(hist))
        denom = sum(hist)
        mean = numer / denom
        results[name] = dict(cases=len(weights), mean_full=round(mean, 5),
                             care_sen=(2*numer*net+denom)//(2*denom),
                             gap_sen=(2*numer*(net-250)+denom)//(2*denom)-11605)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Optional pawtwin-shortlist.json to compare")
    args = parser.parse_args()
    result = compare()
    if args.report:
        path = args.report.absolute()
        require(path.is_file() and path == path.resolve() and path.stat().st_size < 16384,
                "Expected a small regular report")
        require(json.loads(path.read_bytes())["conditional_scenarios"] == result,
                "Notebook or operating assumptions differ")
        print("All four scenarios agree with the notebook.")
    print(json.dumps(result, indent=2))
    print("Conditional stress test only. No observed gifts. No cash received.")
