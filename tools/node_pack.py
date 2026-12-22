"""Draws tests of a TypeScript project that may fit, puts each into one program for the sandbox, and tries it with the sandbox's own QuickJS.
For GitHub's runners only: it installs and builds a stranger's code.

    python tools/node_pack.py <owner/name> <results of the runs> <runtime folder> <folder for the programs> [--draw 30]

Needs the package wasmtime, and in TOOLS the packages packages/node.json names. Leaves tasks.jsonl (a taskset of Verify) and tried.json."""
import argparse, collections, json, os, random, re, sys
import sandbox
from look import read, why_not
from python_run import HERE, INSTALL_S, WORK, step
SEED, RUNTIME = 20261218, "quickjs-0.15.1"


def candidates(folder, suite):
    plain = read(os.path.join(folder, suite + ".outcomes.jsonl.gz"))[1]
    ends, places, counts = {t["id"]: t["outcome"] for t in plain}, {}, collections.Counter()
    for t in plain:
        places[t["id"]] = counts[t["file"]]
        counts[t["file"]] += 1
    return [dict(t, place=f"{places[t['id']]}/{counts[t['file']]}") for t in read(os.path.join(folder, suite + ".touch.jsonl.gz"))[1] if t["outcome"] == "passed" == ends.get(t["id"]) and not why_not(t)]


def file_of(test, suite):
    """The test's file from the project's root, and as its runner names it."""
    return test["file"], test["file"].removeprefix(suite.get("files from", "") + "/")


def how(suite, given):
    """What the packer is told of a suite beside its files: its runner, its settings with those given to all, and by what ts-node compiles it."""
    env = {**given, **suite.get("env", {})}
    found = {"runner": suite["runner"], "options": suite.get("esbuild", {}), "env": env}
    return dict(found, tsconfig=env.get("TS_NODE_PROJECT", "tsconfig.json")) if "ts-node/register" in suite["command"] else found


def packed(asked, root, out, steps, log, env):
    """What tools/node_pack.mjs asks for each file -> what it says of each, in that order, with its text."""
    os.makedirs(out, exist_ok=True)
    files = os.path.join(out, "files.json")
    with open(files, "w", encoding="utf-8") as f:
        json.dump(asked, f)
    step(steps, "pack", ["node", os.path.join(HERE, "tools", "node_pack.mjs"), root, files, out], 1200, log, cwd=root, env=env)
    path = os.path.join(out, "packed.json")
    said = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else [{"error": "the packer failed"}] * len(asked)
    for i, s in enumerate(said):
        if "error" not in s:
            with open(os.path.join(out, f"{i}.js"), encoding="utf-8") as f:
                s["text"] = f.read()
    return said


def tried(index, test, program, quickjs):
    """One line of tried.json and, when there is a program, the task."""
    row = {"id": test["id"]}
    if "error" in program:
        return dict(row, **{"no program": program["error"]}), None
    if len(program["text"]) > sandbox.OF_A_TASK:
        return dict(row, **{"no program": f"larger than a task may be: {len(program['text']):,} characters"}), None
    return dict(row, characters=len(program["text"]), **quickjs(program["text"], [test["id"], test["place"]])), sandbox.task(index, RUNTIME, "test.js", program["text"], test["id"], test["place"])


def main():
    parser = argparse.ArgumentParser()
    for name in ("repository", "results", "runtime", "out"):
        parser.add_argument(name)
    parser.add_argument("--draw", type=int, default=30)
    o = parser.parse_args()
    out = os.path.abspath(o.out)
    os.makedirs(out, exist_ok=True)
    folder = os.path.join(os.path.abspath(o.results), o.repository.replace("/", "__"))
    about = next(p for p in json.load(open(os.path.join(HERE, "picks", "TypeScript.json"), encoding="utf-8"))["taken"] if p["repository"] == o.repository)
    project = json.load(open(os.path.join(HERE, "projects", "TypeScript.json"), encoding="utf-8"))[o.repository]
    suites = {s.get("name", "tests"): s for s in project["suites"]}
    all_ = {(name, t["id"]): t for name in suites for t in candidates(folder, name)}
    drawn = sorted(random.Random(SEED).sample(sorted(all_), min(o.draw, len(all_))))
    print(f"{o.repository}: {len(drawn)} drawn of {len(all_)}", flush=True)
    root, steps, rows, log = os.path.join(WORK, "code"), [], [], os.path.join(out, "log.txt")
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}
    given = dict(project.get("env", {}))
    clean.update(CI="true", **given)
    os.makedirs(root, exist_ok=True)
    good = step(steps, "fetch", f"git init -q . && git fetch -q --depth 1 https://github.com/{o.repository} {about['commit']} && git checkout -q FETCH_HEAD && git submodule -q update --init --depth 1", INSTALL_S, log, cwd=root)
    if good and "env file" in project:
        for line in open(os.path.join(root, project["env file"]), encoding="utf-8"):
            name, equals, value = line.strip().partition("=")
            if equals and not name.startswith("#"):
                given[name] = value.strip("'\"")
        clean.update(given)
    for name in ("before", "install", "build"):
        for command in project.get(name, ()):
            good = good and step(steps, f"{name}: {command}", command, INSTALL_S, log, cwd=root, env=clean)
    if not good:
        sys.exit("the project is not built")
    quickjs, files = sandbox.quickjs(o.runtime), {}
    for name, id_ in drawn:
        s = suites[name]
        files.setdefault((*file_of(all_[name, id_], s), name), how(s, given))
    programs = dict(zip(files, packed([{"file": real, "name": shown, **told} for (real, shown, _), told in files.items()], root, os.path.join(WORK, "programs"), steps, log, clean)))
    with open(os.path.join(out, "tasks.jsonl"), "w", encoding="utf-8", newline="\n") as tasks:
        ends = sandbox.each(lambda i: tried(i, all_[drawn[i]], programs[(*file_of(all_[drawn[i]], suites[drawn[i][0]]), drawn[i][0])], quickjs), range(len(drawn)))
        for (name, id_), (row, task) in zip(drawn, ends):
            rows.append(dict(row, suite=name))
            if task:
                tasks.write(json.dumps(task) + "\n")
            why = row.get("no program") or re.sub(r"\s+", " ", row["err"])[:700]
            print(f"  {id_}: " + (f"passed {row['characters']:,} characters {row['fuel'] / 1e9:.1f}e9 {row['seconds']} s" if row.get("passed") else f"NOT {row.get('trap') or ''} {why}"), flush=True)
    with open(os.path.join(out, "tried.json"), "w", encoding="utf-8") as f:
        json.dump({"repository": o.repository, "commit": about["commit"], "of": "fits", "may fit": len(all_), "drawn": len(drawn), "steps": steps, "tried": rows}, f, indent=1)
    print(f"{sum(bool(r.get('passed')) for r in rows)} of {len(rows)} pass in the sandbox's QuickJS")


if __name__ == "__main__":
    main()
