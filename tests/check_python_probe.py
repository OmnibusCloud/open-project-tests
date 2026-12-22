"""Runs the probe on tests/python_sample, whose tests touch known things, and holds what it wrote against that.

    python tests/check_python_probe.py       needs pytest, attrs, PyYAML and numpy; prints what differs and exits with 1"""
import gzip
import json
import os
import subprocess
import sys
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
P, O, C, F = "tests/test_prices.py::", "tests/test_outside.py::", "tests/test_compiled.py::", "tests/test_conftest.py::"
TOUCHES = {  # what a test must be said to touch, exactly; "looks" is left out of the comparison
    P + "test_pure": set(), P + "test_plain_and_inner": set(), P + "test_clock": {"clock"}, P + "test_chance": {"chance"}, P + "test_seeded_is_not_chance": set(),
    P + "test_thread": {"threads"}, P + "test_thread_again": {"threads"}, P + "test_reads_beside": {"read"}, P + "test_writes": {"written"}, P + "test_network": {"network"},
    P + "test_process": {"processes"}, P + "test_fixture_first": {"read"}, P + "test_fixture_second": {"read"}, P + "test_captured": set(), P + "test_late_import": set(),
    P + "test_fails": set(), P + "test_expected_to_fail": set(), P + "test_skipped": set(), O + "test_outside_pure": set(), O + "test_outside_compiled": {"native"},
    C + "test_does_without_its_compiled_part": {"native"}, C + "test_array": {"native"}, F + "test_beside_a_conftest": set(), F + "test_uses_its_fixture": set()}
FUNCTIONS = {P + "test_pure": {("total", True)}, P + "test_plain_and_inner": {("plain", False), ("outer", False), ("inner", True)}, P + "test_clock": {("now", False)},
             P + "test_chance": {("drawn", False)}, P + "test_late_import": set()}
OUTCOMES = {P + "test_fails": "failed", P + "test_expected_to_fail": "xfail", P + "test_skipped": "skipped"}


def run(mode):
    out = os.path.join(tempfile.mkdtemp(), "out.jsonl.gz")
    root = os.path.join(HERE, "python_sample")
    env = dict(os.environ, PROBE_MODE=mode, PROBE_ROOT=root, PROBE_OUT=out, PYTHONPATH=os.pathsep.join([os.path.join(os.path.dirname(HERE), "probes"), root]), PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "python_probe", "-p", "no:cacheprovider"], cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(out):
        sys.exit(done.stdout.decode(errors="replace"))
    with gzip.open(out, "rt", encoding="utf-8") as f:
        head, *rows = map(json.loads, f)
    return head, {r["id"]: r for r in rows}


def main():
    wrong = []

    def same(what, got, expected):
        if got != expected:
            wrong.append(f"{what}: {got}, expected {expected}")

    _, plain = run("outcomes")
    head, rows = run("touch")
    same("tests", set(rows), set(TOUCHES))
    for name in TOUCHES:
        row = rows.get(name, {})
        same(f"{name} touches", {k for k in row.get("touch", {}) if k != "looks"}, TOUCHES[name])
        same(f"{name} ends", row.get("outcome"), OUTCOMES.get(name, "passed"))
        same(f"{name} ends without the probe", plain.get(name, {}).get("outcome"), OUTCOMES.get(name, "passed"))
    for name, expected in FUNCTIONS.items():
        same(f"{name} enters", {(head["functions"][i][2], head["functions"][i][3]) for i in rows[name]["functions"]}, expected)
    same("needs of the prices", rows[P + "test_pure"]["needs"], [])
    same("may need of the prices", "numpy" in rows[P + "test_pure"]["may need"], True)
    same("needs of the outside", {"attr", "yaml"} <= set(rows[O + "test_outside_pure"]["needs"]), True)
    same("yaml is compiled", bool(head["packages"]["yaml"]["compiled"]), True)
    same("attr is not", head["packages"]["attr"]["compiled"], [])
    same("entered", rows[O + "test_outside_pure"]["entered"], ["attr"])
    same("a conftest is not the test's need", rows[F + "test_beside_a_conftest"]["needs"], [])
    same("a fixture's package is the test's", rows[F + "test_uses_its_fixture"]["entered"], ["yaml"])
    row = rows[C + "test_array"]
    same("numpy cannot be loaded without its compiled code", any(m.startswith("numpy.") for m in row["needs compiled"]), True)
    same("markupsafe can", ([m for m in row["needs compiled"] if m.startswith("markupsafe")], "markupsafe._speedups" in row["may need compiled"]), ([], True))
    same("the compiled module is named", rows[C + "test_does_without_its_compiled_part"]["touch"].get("native"), ["markupsafe._speedups"])
    same("yaml does without", ([m for m in rows[O + "test_outside_pure"]["needs compiled"] if "yaml" in m], "yaml._yaml" in rows[O + "test_outside_pure"]["may need compiled"]), ([], True))
    print("\n".join(wrong) or f"the probe says what it should of {len(rows)} tests")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
