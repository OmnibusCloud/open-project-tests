"""The drawn tests that passed outside Verify, in Verify on Windows, Linux and macOS (RULES.md, section 7).

    python tools/systems.py make <folder> <taskset.jsonl> [--state <state.json>] [--most <megabytes>]
    python tools/systems.py take <taskset.jsonl> <report.json> <provenance.json> --state <state.json>
    python tools/systems.py look --state <state.json>

The folder holds <language>/<project>/tasks.jsonl and tried.json, as the workflows leave them. "make" puts the tasks that still lack a system into one taskset, and beside it
which test each of them is; "take" adds what a run of that taskset said, on which systems and for how much fuel; "look" sums it up. A run of Verify with integrity sampling of 100% runs every task on
two machines, so the three systems are there after a few runs."""
import argparse, collections, glob, json, os
SYSTEMS = ("windows", "linux", "macos")
SAYS_NOTHING = ("runtimeunavailable", "noresult")   # of the test: no machine ran it


def system(target):
    """windows, linux or macos, of what Verify calls a machine's platform ("linux-x64", "macos-arm64")."""
    known = target.lower().replace("osx", "macos").replace("win-", "windows-")
    return next((s for s in SYSTEMS if known.startswith(s)), target)


def load(path):
    return json.load(open(path, encoding="utf-8")) if path and os.path.exists(path) else {}


def keep(path, what):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(what, f, indent=1, sort_keys=True)


def lacks(seen):
    """The systems a test has not passed on yet; none when it failed on one, for then it does not fit."""
    return [] if any(not s["passed"] for s in seen.values()) else [s for s in SYSTEMS if s not in {system(t) for t in seen}]


def make(folder, taskset, state, most):
    keys, size, left = [], 0, 0
    with open(taskset, "w", encoding="utf-8", newline="\n") as out:
        for path in sorted(glob.glob(os.path.join(folder, "*", "*", "tasks.jsonl"))):
            place = os.path.dirname(path)
            project, language = os.path.basename(place), os.path.basename(os.path.dirname(place))
            tried = load(os.path.join(place, "tried.json"))
            tried = tried["tried"] if isinstance(tried, dict) else tried
            for line in open(path, encoding="utf-8"):
                task = json.loads(line)
                test = tried[task["index"]]
                key = f"{language} | {project} | {test.get('suite', 'tests')} | {test['id']}"
                if not test.get("passed") or not lacks(state.get(key, {})):
                    continue
                task["index"] = len(keys)
                text = json.dumps(task) + "\n"
                if size + len(text) > most:
                    left += 1
                    continue
                size += len(text)
                keys.append(key)
                out.write(text)
    keep(taskset + ".keys.json", keys)
    print(f"{len(keys)} tasks, {size / 1e6:.0f} MB" + (f"; {left} more wait for the next taskset" if left else ""))


def take(taskset, report, provenance, state):
    """What a run said. Verify gives one verdict of a task, which both of its machines gave, or it says that they did not agree."""
    keys = load(taskset + ".keys.json")
    ends = {r["index"]: r["verdict"].lower() for r in load(report)["results"]}
    for batch in load(provenance)["batches"]:
        for told in batch["metrics"]:
            if "fault" in told or ends[told["index"]] in SAYS_NOTHING:
                continue
            seen = state.setdefault(keys[told["index"]], {})
            before = seen.get(batch["runtime_target"])
            now = {"passed": ends[told["index"]] == "pass", "verdict": ends[told["index"]], "fuel": told["fuel"]}
            if before and before != now:
                print("NOT THE SAME twice on", batch["runtime_target"], keys[told["index"]], before, now)
            seen[batch["runtime_target"]] = now


def look(state):
    counts, unequal = collections.defaultdict(collections.Counter), 0
    for key, seen in state.items():
        language, project, *_ = key.split(" | ")
        counts[language, project]["all"] += 1
        counts[language, project]["failed" if any(not s["passed"] for s in seen.values()) else "lacks " + ", ".join(lacks(seen)) if lacks(seen) else "three systems"] += 1
        if len({s["fuel"] for s in seen.values()}) > 1:
            unequal += 1
            print("fuel differs:", key, {t: s["fuel"] for t, s in seen.items()})
    for (language, project), c in sorted(counts.items()):
        print(f"{language} {project.replace('__', '/')}: " + ", ".join(f"{n} {what}" for what, n in sorted(c.items()) if what != "all") + f" of {c['all']}")
    print(f"{sum(c['three systems'] for c in counts.values())} of {len(state)} passed on all three systems; {'the same fuel on each' if not unequal else f'{unequal} with different fuel'}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=("make", "take", "look"))
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--state")
    parser.add_argument("--most", type=int, default=200)
    o = parser.parse_args()
    state = load(o.state)
    if o.what == "make":
        make(*o.paths, state, o.most * 1_000_000)
    elif o.what == "take":
        take(*o.paths, state)
        keep(o.state, state)
    else:
        look(state)


if __name__ == "__main__":
    main()
