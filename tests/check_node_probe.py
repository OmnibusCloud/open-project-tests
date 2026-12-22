"""Runs the sample project in tests/node_sample under each runner and compares what the probe wrote with what each test is known to touch.
Needs Node 24 or later, git, and typescript and esbuild in the folder TOOLS. Runs on GitHub's Linux."""
import gzip, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
os.environ["RUNNER_TEMP"] = tempfile.mkdtemp()
import node_run

CASES = {   # name -> (what it touches, the functions with a branch it enters)
    "nothing": (set(), {"pick"}), "an arrow": (set(), {"short"}), "an arrow in a function": (set(), {""}), "no branch": (set(), set()), "a class": (set(), {"constructor", "twice"}),
    "reads": ({"read"}, set()), "reads through the project": ({"read"}, {"load"}), "looks": ({"read"}, set()), "reads later": ({"read"}, set()), "writes": ({"written"}, set()),
    "a server": ({"network"}, set()), "asks the network": ({"network"}, set()), "a process": ({"processes"}, set()), "a thread": ({"threads"}, set()), "a hash": ({"node"}, set()),
    "chance": ({"chance"}, set()), "the clock": ({"clock"}, set()), "WebAssembly": ({"native"}, set()), "a package": ({"read"}, set()),
}
MORE = {"vitest": {"uses what a hook read": ({"read"}, set()), "uses what was read at loading": (set(), set()), "side by side": (set(), set())},
        "node": {"uses what a hook read": ({"read"}, set())}, "mocha": {"uses what a hook read": ({"read"}, set())}, "uvu": {}, "ubq": {}}
PROJECT = {"node": "", "install": ["npm install --no-fund --no-audit", "node plain.cjs"], "suites": [
    {"name": "vitest", "runner": "vitest", "command": "npx vitest run --dir test/vitest"},
    {"name": "node", "runner": "node:test", "command": 'node --test "test/node/*.test.mjs"'},
    {"name": "mocha", "runner": "mocha", "command": 'npx mocha -r ts-node/register "test/mocha/*.spec.ts"', "env": {"TS_NODE_TRANSPILE_ONLY": "true"}},
    {"name": "uvu", "runner": "uvu", "command": 'npx uvu -r ts-node/register/transpile-only test/uvu "\\.test\\.ts$"', "files from": "test/uvu"},
    {"name": "ubq", "runner": "ubq", "command": "npx ubq test/ubq/cases.test.ts"}]}


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        head, *found = map(json.loads, f)
    return head, {r["id"].rpartition(" > ")[2].replace("cases ", "", 1) if "/mocha/" in r["id"] else r["id"].rpartition(" > ")[2]: r for r in found}


work = tempfile.mkdtemp()
source, out = os.path.join(work, "source"), os.path.join(work, "out")
shutil.copytree(os.path.join(HERE, "tests", "node_sample"), source)
git = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@localhost", *a], cwd=source, check=True, capture_output=True, text=True).stdout.strip()
git("init", "-q"), git("add", "-A"), git("commit", "-q", "-m", "sample")
node_run.run_project("sample", git("rev-parse", "HEAD"), source, PROJECT, out)
wrong = 0
for suite in (s["name"] for s in PROJECT["suites"]):
    _, plain = rows(os.path.join(out, suite + ".outcomes.jsonl.gz"))
    head, seen = rows(os.path.join(out, suite + ".touch.jsonl.gz"))
    name = lambda i: head["functions"][i][2]
    for case, (touch, functions) in {**CASES, **MORE[suite]}.items():
        said = seen.get(case) or seen.get("a hook " + case, {})
        first = plain.get(case) or plain.get("a hook " + case, {})
        got = (first.get("outcome"), said.get("outcome"), set(said.get("touch", ())), {name(i) for i in said.get("functions", ())}, said.get("unwatched", False))
        good = got == ("passed", "passed", touch, functions, False)
        wrong += not good
        if not good:
            print("WRONG", suite, "-", case, got, "and not", (touch, functions), said.get("touch"))
    ends = [t.get(c, {}).get("outcome") for t in (plain, seen) for c in ("fails", "left out")]
    known = ["failed", None, "failed", None] if suite == "uvu" else ["failed", "skipped"] * 2
    if ends != known and not (suite == "mocha" and ends == ["failed", None] * 2):
        wrong += 1
        print("WRONG", suite, "- the tests that fail or are left out:", ends)
    if suite == "vitest" and "read" not in seen["uses what was read at loading"]["load"]:
        wrong += 1
        print("WRONG what was read at loading is not noted")
    print(suite, "is looked at:", len(seen), "tests")
lost = [(s["name"], x["step"], x["exit"]) for s in [{"name": "project", "steps": json.load(open(os.path.join(out, "run.json"), encoding="utf-8"))["steps"]}, *json.load(open(os.path.join(out, "run.json"), encoding="utf-8"))["suites"]] for x in s["steps"] if x["exit"] != 0 and x["step"] not in ("outcomes", "touch")]
if lost:
    wrong += 1
    print("WRONG steps that failed:", lost)
if wrong:
    for log in sorted(os.listdir(out)):
        if log.endswith(".log"):
            print("=====", log, open(os.path.join(out, log), encoding="utf-8", errors="replace").read()[-2500:])
print("all as expected" if not wrong else f"{wrong} WRONG")
sys.exit(wrong > 0)
