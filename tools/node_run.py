"""Runs the tests of one TypeScript project twice on GitHub's runner, once as they are and once marked and watched, and writes what each test touched.
For GitHub's runners only: it installs and runs a stranger's code.

    python tools/node_run.py <owner/name> <folder for the results>

Leaves <suite>.outcomes.jsonl.gz, <suite>.touch.jsonl.gz, <suite>.log and run.json, in the form tools/python_run.py leaves them in. TOOLS names the
folder where the packages typescript and esbuild are installed."""
import collections, glob, gzip, json, os, shutil, sys
from python_run import HERE, INSTALL_S, RUN_S, TOUCH_S, WORK, step
PROBES, TOOLS = os.path.join(HERE, "probes"), os.environ.get("TOOLS", "/tmp/tools")
VITEST = ("vitest", "vite-plus")


def rows_of(folder):
    """The lines the probe wrote, process by process."""
    for path in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
        with open(path, encoding="utf-8") as f:
            yield [json.loads(line) for line in f if line.strip()]


def numbered(rows):
    """Tests of one name are told apart by their order."""
    seen = collections.Counter()
    for row in rows:
        seen[row["id"]] += 1
        yield row["id"] if seen[row["id"]] == 1 else f"{row['id']} #{seen[row['id']]}", row


def reported(runner, report, folder, root):
    """[{id, file, outcome}] as the runner tells it."""
    relative = lambda file: os.path.relpath(os.path.realpath(file), root).replace(os.sep, "/")
    if runner in VITEST:
        if not os.path.exists(report):
            return []
        with open(report, encoding="utf-8") as f:
            said = json.load(f)
        ends = {"passed": "passed", "failed": "failed"}
        return [{"id": relative(r["name"]) + " > " + " > ".join([*t["ancestorTitles"], t["title"]]), "file": relative(r["name"]), "outcome": ends.get(t["status"], "skipped")}
                for r in said["testResults"] for t in r["assertionResults"]]
    if runner == "node:test":
        if not os.path.exists(report):
            return []
        with open(report, encoding="utf-8") as f:
            return [{"id": relative(t["file"]) + " > " + t["test"], "file": relative(t["file"]), "outcome": t["outcome"]} for t in map(json.loads, f)]
    return [{"id": named(t, runner), "file": t["file"], "outcome": t["outcome"]} for rows in rows_of(folder) for t in rows if "test" in t]


def named(row, runner):
    return row["test"] if runner == "ubq" else f"{row['file']} > {row['test']}"


def watched(folder, runner):
    """id -> what the test touched, with what its file did for all its tests."""
    for rows in rows_of(folder):
        shared = [r for r in rows if "shared" in r]
        for t in (r for r in rows if "test" in r):
            touch, load, functions = {k: list(v) for k, v in t.get("touch", {}).items()}, {}, set(t.get("functions", ()))
            for s in shared:
                if s["shared"] not in ("*", t["file"]) or s.get("kind") == "clock":   # between tests it is the runner's libraries that look at the clock
                    continue
                if "function" in s:
                    if s["shared"] != "*":
                        functions.add(s["function"])
                    continue
                known = (load if s["while"] == "load" else touch).setdefault(s["kind"], [])
                if len(known) < 5 and s["what"] not in known:
                    known.append(s["what"])
            yield {"id": named(t, runner), "seconds": t["ms"] / 1000, "touch": touch, "load": load, "functions": sorted(functions), **({"beside": t["beside"]} if "beside" in t else {})}


def write(path, head, rows):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for row in (head, *rows):
            print(json.dumps(row), file=f)


def main(repository, out):
    about = next(p for p in json.load(open(os.path.join(HERE, "picks", "TypeScript.json"), encoding="utf-8"))["taken"] if p["repository"] == repository)
    run_project(repository, about["commit"], f"https://github.com/{repository}", json.load(open(os.path.join(HERE, "projects", "TypeScript.json"), encoding="utf-8"))[repository], out)


def run_project(repository, commit, source, project, out):
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    root = os.path.join(os.path.realpath(WORK), "code")
    os.makedirs(root)
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}
    clean.update(CI="true", **project.get("env", {}))
    steps, log = [], os.path.join(out, "install.log")
    suites = [dict(s, name=s.get("name", "tests")) for s in project["suites"]]
    done = {"repository": repository, "commit": commit, "language": "TypeScript", "node": project["node"], "steps": steps, "suites": [{"name": s["name"], "runner": s["runner"], "steps": []} for s in suites]}

    def leave():
        with open(os.path.join(out, "run.json"), "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)

    fetch = f"git init -q . && git fetch -q --depth 1 {source} {commit} && git checkout -q FETCH_HEAD && git submodule -q update --init --depth 1"
    good = step(steps, "fetch", fetch, INSTALL_S, log, cwd=root)
    if good and "env file" in project:
        for line in open(os.path.join(root, project["env file"]), encoding="utf-8"):
            name, equals, value = line.strip().partition("=")
            if equals and not name.startswith("#"):
                clean[name] = value.strip("'\"")
    for name in ("before", "install", "build"):
        for command in project.get(name, ()):
            good = good and step(steps, f"{name}: {command}", command, INSTALL_S, log, cwd=root, env=clean)
    leave()
    if not good:
        return

    def run(suite, mode, about_it):
        """Runs the suite; the tests as its runner tells them."""
        folder, report = os.path.join(WORK, f"{suite['name']}.{mode}"), os.path.join(WORK, f"{suite['name']}.{mode}.report")
        env = dict(clean, **suite.get("env", {}), **(suite.get("touch env", {}) if mode == "touch" else {}), PROBE_MODE=mode, PROBE_ROOT=root, PROBE_OUT=folder)
        env["NODE_OPTIONS"] = " ".join(x for x in (env.get("NODE_OPTIONS"), "--require=" + os.path.join(PROBES, "node_probe.cjs")) if x)
        command = suite["command"]
        if suite["runner"] in VITEST:
            command += f" --reporter=json --outputFile={report} --coverage.enabled=false"
        elif suite["runner"] == "mocha":
            command += " -r " + os.path.join(PROBES, "mocha_hooks.cjs")
        elif suite["runner"] == "node:test":
            command = command.replace("--test ", f"--test --test-reporter={os.path.join(PROBES, 'node_reporter.mjs')} --test-reporter-destination={report} ", 1)
        step(about_it["steps"], mode, command, RUN_S if mode == "outcomes" else TOUCH_S, os.path.join(out, suite["name"] + ".log"), cwd=os.path.join(root, suite.get("dir", ".")), env=env)
        tests = reported(suite["runner"], report, folder, root)
        for t in tests if "files from" in suite else ():   # the runner names its files from there; the name of the test stays its own
            t["file"] = suite["files from"] + "/" + t["file"]
        return folder, tests

    node = lambda *a: ["node", os.path.join(HERE, "tools", a[0]), a[1], root, *a[2:]] if a[0].endswith(".cjs") else ["node", os.path.join(HERE, "tools", a[0]), root, *a[1:]]
    tools = dict(clean, TYPESCRIPT=os.path.join(TOOLS, "node_modules", "typescript"), ESBUILD=os.path.join(TOOLS, "node_modules", "esbuild"))
    if any(s["runner"] == "uvu" for s in suites):
        step(steps, "uvu", node("node_mark.cjs", "uvu"), 600, log, env=tools)
    needs = {}
    for suite, about_it in zip(suites, done["suites"]):
        _, tests = run(suite, "outcomes", about_it)
        write(os.path.join(out, suite["name"] + ".outcomes.jsonl.gz"), {"mode": "outcomes", "node": project["node"], "runner": suite["runner"]}, ({"id": i, "file": t["file"], "outcome": t["outcome"]} for i, t in numbered(tests)))
        lists, found = os.path.join(WORK, suite["name"] + ".files.json"), os.path.join(WORK, suite["name"] + ".needs.json")
        json.dump(sorted({t["file"] for t in tests}), open(lists, "w", encoding="utf-8"))
        step(about_it["steps"], "needs", node("node_needs.mjs", lists, found, json.dumps(suite.get("esbuild", {}))), 1200, log, cwd=root, env=tools)
        needs[suite["name"]] = json.load(open(found, encoding="utf-8")) if os.path.exists(found) else {}
        leave()
    table = os.path.join(WORK, "functions.json")
    good = step(steps, "mark functions", node("node_mark.cjs", "functions", table), 1200, log, env=tools)
    for command in project.get("build", ()):
        step(steps, f"build again: {command}", command, INSTALL_S, log, cwd=root, env=clean)
    marked = json.load(open(table, encoding="utf-8")) if good else []
    for suite, about_it in zip(suites, done["suites"]):
        step(about_it["steps"], "mark tests", node("node_mark.cjs", "tests", suite["runner"], os.path.join(WORK, suite["name"] + ".files.json")), 600, log, env=tools)
        folder, tests = run(suite, "touch", about_it)
        seen = collections.defaultdict(list)
        for w in watched(folder, suite["runner"]):
            seen[w["id"]].append(w)
        rows, packages = [], {}
        for i, t in numbered(tests):
            w = seen[t["id"]].pop(0) if seen[t["id"]] else {"seconds": 0, "touch": {}, "load": {}, "functions": [], "unwatched": True}
            n = needs[suite["name"]].get(t["file"], {})
            for p, modules in n.get("packages", {}).items():
                packages.setdefault(p, {"modules": 0, "compiled": []})["modules"] = max(modules, packages.get(p, {}).get("modules", 0))
            rows.append({**w, "id": i, "file": t["file"], "outcome": t["outcome"], "entered": [], "needs": sorted(n.get("packages", {})), "may need": [], "needs compiled": n.get("compiled", []), "may need compiled": [],
                         **({"unknown": n["unknown"][:10]} if n.get("unknown") else {})})
        write(os.path.join(out, suite["name"] + ".touch.jsonl.gz"), {"mode": "touch", "node": project["node"], "runner": suite["runner"], "functions": marked, "packages": packages, "files": needs[suite["name"]]}, rows)
        leave()
        print(f"{suite['name']}: {len(tests)} tests, {sum(1 for r in rows if r.get('unwatched') and r['outcome'] == 'passed')} of the passed ones unwatched", flush=True)
    leave()


if __name__ == "__main__":
    main(*sys.argv[1:3])
