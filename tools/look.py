"""What the two runs of the projects say: how many tests pass, how many touch nothing the sandbox lacks, what keeps the others out.

    python tools/look.py <folder with a folder for each project> [--json <file>]"""
import collections, glob, gzip, json, os, sys
SANDBOX_HAS = {"numpy", "sympy", "mpmath"}   # what Verify's Python brings; a task takes one runtime, so numpy and sympy are not had together
KINDS = ("network", "processes", "threads", "written", "read", "node", "native")   # in this order the first one is named as the reason
MODULE = 8 << 20   # the largest module a task of Verify brings


def read(path):
    if not os.path.exists(path):
        return None, []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        head, *rows = map(json.loads, f)
    return head, rows


def why_not(test):
    """What the sandbox lacks for this test, all of it; empty when it may fit. Compiled code that the program can do without keeps no test out:
    what cannot be told here is settled by the run in the sandbox."""
    has = lambda module: module.split(".")[0] in SANDBOX_HAS
    reasons = [k for k in KINDS if k in test["touch"] and k != "native"]
    needed = [m for m in test["needs compiled"] if not has(m)]
    known = {m.split(".")[0] for m in test["may need compiled"] + test["needs compiled"]}
    called = [m for m in test["touch"].get("native", ()) if not has(m) and m.split(".")[0] not in known]
    if "module" in test:   # Rust: the test stands in a module built for the sandbox
        reasons += ["does not build for the sandbox"] if test["module"] is None else ["its module is too large"] if test["module"] > MODULE else []
    if test.get("unwatched") or "unwatched" in test["touch"]:
        reasons.append("not seen by the probe")
    return reasons + (["compiled code to load it: " + ", ".join(sorted({m.split(".")[0] for m in needed})[:3])] if needed else []) + (["compiled code called: " + called[0]] if called else [])


def project(folder):
    run = json.load(open(os.path.join(folder, "run.json"), encoding="utf-8"))
    total = collections.Counter()
    first, every, outside, compiled = (collections.Counter() for _ in range(4))
    reached, fitting, seconds = set(), set(), 0
    for suite in run["suites"]:
        _, plain = read(os.path.join(folder, suite["name"] + ".outcomes.jsonl.gz"))
        head, watched = read(os.path.join(folder, suite["name"] + ".touch.jsonl.gz"))
        ends = {t["id"]: t["outcome"] for t in plain}
        total["listed"] += len(ends)
        total["passed"] += sum(o == "passed" for o in ends.values())
        for t in watched:
            if t["outcome"] != "passed" or ends.get(t["id"]) != "passed":
                total["passed once only"] += ends.get(t["id"]) == "passed"
                continue
            total["counted"] += 1
            seconds += t["seconds"]
            functions = {(suite["name"], *head["functions"][i][:3]) for i in t["functions"] if head["functions"][i][3]}
            reached |= functions
            reasons = why_not(t)
            if reasons:
                first[reasons[0].split(":")[0]] += 1
                compiled.update(r for r in reasons if ":" in r)
                every.update(r.split(":")[0] for r in reasons)
            else:
                total["may fit"] += 1
                fitting |= functions
                outside.update(t["needs"])
    return {"repository": run["repository"], "commit": run["commit"], **total, "functions": len(reached), "functions of those that may fit": len(fitting), "seconds": round(seconds, 1), **({"tests in the documentation": run["doctests"]} if "doctests" in run else {}),
            "first reason": dict(first.most_common()), "every reason": dict(every.most_common()), "compiled": dict(compiled.most_common(6)), "packages of those that may fit": dict(outside.most_common(12)),
            "steps that failed": [f"{s['name']}: {x['step']} ended with {x['exit']}" for s in [{"name": "project", "steps": run.get("steps", [])}, *run["suites"]] for x in s["steps"] if x["exit"] != 0]}


def main(folder, *options):
    rows = [project(os.path.dirname(p)) for p in sorted(glob.glob(os.path.join(folder, "*", "run.json")))]
    for r in rows:
        share = lambda a, b: f"{100 * r.get(a, 0) / r[b]:.0f}%" if r.get(b) else "-"
        print(f"{r['repository']}: {r.get('listed', 0)} listed, {r.get('passed', 0)} pass, {r.get('counted', 0)} counted; may fit {r.get('may fit', 0)} ({share('may fit', 'counted')}); "
              f"functions with a branch {r['functions']}, of those that may fit {r['functions of those that may fit']} ({share('functions of those that may fit', 'functions')})")
        for k in ("first reason", "compiled", "packages of those that may fit", "steps that failed"):
            if r[k]:
                print(f"    {k}: {r[k]}")
    if options[:1] == ("--json",):
        with open(options[1], "w", encoding="utf-8", newline="\n") as f:
            json.dump(rows, f, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
