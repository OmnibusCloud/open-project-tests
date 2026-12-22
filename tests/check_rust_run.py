"""Runs the sample project in tests/rust_sample and compares what was written with what each test is known to touch, to enter and to do in the sandbox.
Needs rustup, strace, git and the packages wasmtime, tree-sitter and tree-sitter-rust. Runs on GitHub's Linux."""
import gzip, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
os.environ["RUNNER_TEMP"] = tempfile.mkdtemp()
import rust_run

CASES = {   # name -> (what it touches, the functions with a branch it enters, whether it passes in the sandbox; None where it is not tried)
    "tests::nothing": (set(), {"pick"}, True), "tests::no_branch": (set(), set(), True), "tests::generic": (set(), {"kind"}, True), "tests::in_a_closure": (set(), set(), True),
    "tests::a_method": (set(), {"twice"}, True), "tests::chance": ({"chance"}, set(), True), "tests::panics": (set(), set(), False),
    "reads": ({"read"}, set(), None), "looks": ({"looks"}, set(), False), "writes": ({"written"}, set(), None), "a_server": ({"network"}, set(), None), "a_process": ({"processes"}, set(), None),
    "a_thread": ({"threads"}, set(), None), "clean": (set(), {"pick"}, True),
}


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        head, *found = map(json.loads, f)
    return head, {r["id"].rpartition(" ")[2]: r for r in found}


work = tempfile.mkdtemp()
source, out = os.path.join(work, "source"), os.path.join(work, "out")
shutil.copytree(os.path.join(HERE, "tests", "rust_sample"), source)
git = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@localhost", *a], cwd=source, check=True, capture_output=True, text=True).stdout.strip()
git("init", "-q"), git("add", "-A"), git("commit", "-q", "-m", "sample")
rust_run.run_project("sample", git("rev-parse", "HEAD"), source, {"tests": [""]}, out)
_, plain = rows(os.path.join(out, "tests.outcomes.jsonl.gz"))
head, seen = rows(os.path.join(out, "tests.touch.jsonl.gz"))
wrong = 0
if [f[2] for f in head["functions"]] != ["pick", "kind", "twice"]:
    wrong += 1
    print("WRONG table of functions:", head["functions"])
for case, (touch, functions, there) in CASES.items():
    said = seen.get(case, {})
    got = (plain.get(case, {}).get("outcome"), said.get("outcome"), set(said.get("touch", ())) - {"chance"}, {head["functions"][i][2] for i in said.get("functions", ())}, said.get("tried", {}).get("passed"))
    if got != ("passed", "passed", touch - {"chance"}, functions, there) or "chance" in touch and "chance" not in said["touch"]:
        wrong += 1
        print("WRONG", case, got, "and not", (touch, functions, there), json.dumps(said)[:900])
ends = {c: plain.get(c, {}).get("outcome") for c in ("tests::fails", "tests::left_out")}
if ends != {"tests::fails": "failed", "tests::left_out": "skipped"} or "tests::fails" in seen:
    wrong += 1
    print("WRONG the tests that fail or are left out:", ends)
done = json.load(open(os.path.join(out, "run.json"), encoding="utf-8"))
if done["doctests"] != 1:
    wrong += 1
    print("WRONG number of tests in the documentation:", done["doctests"])
with open(os.path.join(out, "tasks.jsonl"), encoding="utf-8") as f:
    tasks = {t["args"][1]: t for t in map(json.loads, f)}
there = {c for c, (touch, _, passes) in CASES.items() if passes and "looks" not in touch}
if set(tasks) != there or any(t["runtime"] != "wasi" or not t["suite"][0]["expected_stdout"].endswith("finished in 0.00s\n\n") or "id" in t for t in tasks.values()):
    wrong += 1
    print("WRONG tasks:", sorted(tasks), [dict(t, sources=0) for t in tasks.values()][:1])
if wrong:
    print(json.dumps(done, indent=1), open(os.path.join(out, "log.txt"), encoding="utf-8", errors="replace").read()[-4000:])
print("all as expected" if not wrong else f"{wrong} WRONG")
sys.exit(wrong > 0)
