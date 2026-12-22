"""Two made-up runs of Verify over three tests, read by tools/systems.py: what lacks a system comes into the next taskset, what failed does not.

    python tests/check_systems.py"""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import fits, systems

work = tempfile.mkdtemp()
at = lambda *names: os.path.join(work, *names)
place = at("tasks", "Rust", "a__b")
os.makedirs(place)
with open(os.path.join(place, "tasks.jsonl"), "w", encoding="utf-8") as f:
    for i in (0, 1, 2, 3):
        f.write(json.dumps({"index": i, "runtime": "wasi"}) + "\n")
systems.keep(os.path.join(place, "tried.json"), [{"id": "one", "passed": True}, {"id": "no", "no program": "too large"}, {"id": "two", "passed": True}, {"id": "three", "passed": True}])
wrong, state = [], {}


def run(name, verdicts, *batches):
    systems.keep(at(name + ".report.json"), {"results": [{"index": i, "verdict": v} for i, v in enumerate(verdicts)]})
    systems.keep(at(name + ".provenance.json"), {"batches": [{"runtime_target": target, "metrics": [dict({"index": i, "fuel": fuel}, **({"fault": "gone"} if fuel is None else {})) for i, fuel in metrics.items()]} for target, metrics in batches]})
    systems.take(at(name), at(name + ".report.json"), at(name + ".provenance.json"), state)


def expect(what, got, must):
    if got != must:
        wrong.append(what)
        print("WRONG", what, got, "and not", must)


def asked(name):
    systems.make(at("tasks"), at(name), state, 1000)
    return [k.split(" | ")[-1] for k in systems.load(at(name + ".keys.json"))]


expect("the first taskset", asked("first"), ["one", "two", "three"])
expect("its indices", [json.loads(line)["index"] for line in open(at("first"), encoding="utf-8")], [0, 1, 2])
run("first", ["Pass", "Fail", "Pass"], ("linux-x64", {0: 5, 1: 6, 2: 7}), ("windows-x64", {0: 5, 1: 6}), ("macos-arm64", {2: None}))
expect("what lacks a system", {k.split(" | ")[-1]: systems.lacks(s) for k, s in state.items()}, {"one": ["macos"], "two": [], "three": ["windows", "macos"]})
expect("the second taskset", asked("second"), ["one", "three"])
run("second", ["Pass", "NoResult"], ("macos-arm64", {0: 5}), ("windows-x64", {1: 0}))
expect("after the second", {k.split(" | ")[-1]: systems.lacks(s) for k, s in state.items()}, {"one": [], "two": [], "three": ["windows", "macos"]})
expect("the third taskset", asked("third"), ["three"])
systems.look(state)

# The measure: a share of the drawn tests that did not pass on all three takes the same share of it, and one that still lacks a system is no number yet.
os.makedirs(at("results"))
fits.HERE = work
systems.keep(at("results", "three-systems.json"), state)
try:
    expect("a test that lacks a system", fits.on_three_systems(), "an error")
except SystemExit as told:
    expect("a test that lacks a system", str(told), "Rust | a__b | tests | three: not run yet on windows, macos")
systems.keep(at("results", "three-systems.json"), {k: s for k, s in state.items() if not k.endswith("three")})
expect("a project's drawn tests on three systems", fits.on_three_systems(), {("Rust", "a__b"): (2, 1)})
whole = lambda *verify: fits.project(os.path.join(HERE, "results", "Rust", "rust-random__rand"), "", False, *verify)["measure"]
expect("the measure of rand without Verify, with half and with none of its tests", [whole(), whole((29, 29)), whole((2, 1)), whole((29, 0))], [1.0, 1.0, 0.5, 0.0])
print("all as expected" if not wrong else f"{len(wrong)} WRONG")
sys.exit(bool(wrong))
