"""What fits the sandbox, by project and by language: the measure of the check (RULES.md, sections 4 and 7).

    python tools/fits.py <language> [--stand-ins] [--json <file>]

Reads results/<language> and, for Python and TypeScript, the drawn tests in results/<language>-sandbox; of a Rust project every test that may fit was run.
results/three-systems.json, where it is there, says how the drawn tests that passed ended in Verify on Windows, Linux and macOS (tools/systems.py): the measure keeps the share of them that
passed on all three.
--stand-ins reads results/<language>-stand-ins and counts a test that passes with them as well: noted apart from the result."""
import glob, json, math, os, statistics, sys
from look import read, why_not
from systems import lacks
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def interval(good, of, z=1.96):
    """Wilson's 95% interval of a share."""
    if not of:
        return 0.0, 0.0
    p, d = good / of, 1 + z * z / of
    middle, half = (p + z * z / (2 * of)) / d, z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of)) / d
    return max(0.0, middle - half), min(1.0, middle + half)


def on_three_systems():
    """Of every project, how many of its drawn tests went to Verify and how many passed on all three systems; a test that still lacks one is an error, for its share would be a guess."""
    path, projects = os.path.join(HERE, "results", "three-systems.json"), {}
    for key, seen in (json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}).items():
        language, name, *_ = key.split(" | ")
        if left := lacks(seen):
            raise SystemExit(f"{key}: not run yet on {', '.join(left)}")
        went, passed = projects.get((language, name), (0, 0))
        projects[language, name] = went + 1, passed + all(s["passed"] for s in seen.values())
    return projects


def project(folder, drawn, with_stand_ins=False, verify=None):
    """The project's functions with a branch, those of the tests that may fit, and what is left of them by the tests that do."""
    run = json.load(open(os.path.join(folder, "run.json"), encoding="utf-8"))
    counted, may, reached, fitting, sure = 0, 0, set(), set(), set()
    tried = json.load(open(drawn, encoding="utf-8"))["tried"] if os.path.exists(drawn) else None
    ends_there = {(t.get("suite", "tests"), t["id"]): bool(t.get("passed") or with_stand_ins and t.get("with stand-ins", {}).get("passed")) for t in tried or ()}
    for suite in run["suites"]:
        ends = {t["id"]: t["outcome"] for t in read(os.path.join(folder, suite["name"] + ".outcomes.jsonl.gz"))[1]}
        head, watched = read(os.path.join(folder, suite["name"] + ".touch.jsonl.gz"))
        for t in watched:
            if not t["outcome"] == "passed" == ends.get(t["id"]):
                continue
            counted += 1
            functions = {(suite["name"], *head["functions"][i][:3]) for i in t["functions"] if head["functions"][i][3]}
            reached |= functions
            if why_not(t):
                continue
            may += 1
            fitting |= functions
            if "tried" in t:   # Rust
                ends_there[suite["name"], t["id"]] = bool(t["tried"].get("passed"))
            if ends_there.get((suite["name"], t["id"])):
                sure |= functions
    row = {"repository": run["repository"], "tests": counted, "may fit": may, "functions": len(reached), "of those that may fit": len(fitting)}
    if may and not ends_there:
        return dict(row, **{"not tried": True})
    ran, passed, of = len(ends_there), sum(ends_there.values()), len(reached)
    if ran == may:   # all of them were run: nothing is estimated
        low = high = by = len(sure)
    else:
        by, (low, high) = passed / ran * len(fitting), (s * len(fitting) for s in interval(passed, ran))
    if verify:
        went, stayed = verify
        by, low, high = (n * stayed / went for n in (by, low, high))
    share = lambda n: n / of if of else None if counted else 0.0   # without tests it stays in the count, as none
    row = dict(row, tried=ran, fit=passed, measure=share(by), **{"from": share(low), "to": share(high)})
    return dict(row, **{"in Verify": verify[0], "on three systems": verify[1]}) if verify else row


def main(language, *options):
    taken = [p["repository"] for p in json.load(open(os.path.join(HERE, "picks", language + ".json"), encoding="utf-8"))["taken"]]
    rows, apart, systems = {}, "--stand-ins" in options, on_three_systems()
    options = [x for x in options if x != "--stand-ins"]
    for path in glob.glob(os.path.join(HERE, "results", language, "*", "run.json")):
        folder = os.path.dirname(path)
        row = project(folder, os.path.join(HERE, "results", language + ("-stand-ins" if apart else "-sandbox"), os.path.basename(folder) + ".fits.json"), apart,
                      systems.get((language, os.path.basename(folder))))
        rows[row["repository"]] = row
    percent = lambda x: "-" if x is None else f"{x:.0%}"
    for name in taken:
        r = rows.get(name)
        print(f"{name}: " + ("no results yet" if r is None else f"{r['may fit']} of {r['tests']} tests may fit" + (", not tried yet" if "not tried" in r else
              f"; {r['fit']} of {r['tried']} tried fit" + (f", {r['on three systems']} of {r['in Verify']} on three systems" if "in Verify" in r else "") + f"; functions {percent(r['measure'])}" + (f" ({percent(r['from'])} to {percent(r['to'])})" if r["from"] != r["to"] else "") + f" of {r['functions']}")))
    middle = lambda names, none: [r["measure"] if r["measure"] is not None else none for n in names if (r := rows.get(n)) and "measure" in r and (r["measure"] is not None or none is not None)]
    for what, names in (("all twelve", taken), ("the eight by downloads", taken[:8]), ("the four by stars", taken[8:])):
        some, every = middle(names, None), middle(names, 0.0)
        if some:
            print(f"{what}: median {statistics.median(some):.0%} of {len(some)} projects with a share, {statistics.median(every):.0%} when the {len(every) - len(some)} without one count as none")
    if options[:1] == ["--json"]:
        with open(options[1], "w", encoding="utf-8", newline="\n") as f:
            json.dump([rows[n] for n in taken if n in rows], f, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
