"""Applies a patch of new tests to one TypeScript project on GitHub's runner and runs the project's own tests before and after it, by the project's own
runner. For GitHub's runners only: it installs and runs a stranger's code.

    python tools/node_patch.py <owner/name> <file.patch> <result.json>

Good is: the patch applies as it is, touches nothing but tests, every new test passes, and every test that passed before still does. The projects whose
runner is vitest or node:test can be asked."""
import json, os, pathlib, re, subprocess, sys
from node_run import PROBES, VITEST, numbered, reported
from node_tree import built, listed
from python_run import RUN_S, WORK, step
OF_TESTS = re.compile(r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.[cm]?[jt]sx?$")


def ends(root, clean, suites, when, log):
    """id -> how the test ended, as the runner tells it."""
    found = {}
    for suite in suites:
        report, command = os.path.join(WORK, f"{suite.get('name', 'tests')}.{when}.report"), suite["command"]
        if suite["runner"] in VITEST:
            command += f" --reporter=json --outputFile={report} --coverage.enabled=false"
        else:
            command = command.replace("--test ", f"--test --test-reporter={pathlib.Path(PROBES, 'node_reporter.mjs').as_uri()} --test-reporter-destination={report} ", 1)
        step([], f"{when}: {suite.get('name', 'tests')}", command, RUN_S, log, cwd=os.path.join(root, suite.get("dir", ".")), env=dict(clean, **suite.get("env", {})))
        found.update((name, test["outcome"]) for name, test in numbered(reported(suite["runner"], report, None, root)))
    return found


def judge(files, before, after):
    """What came of the patch; "wrong" is empty when all is well."""
    count = lambda all_: {end: sum(1 for one in all_.values() if one == end) for end in sorted(set(all_.values()))}
    new = {name: end for name, end in after.items() if name not in before}
    broken = sorted(name for name, end in before.items() if end == "passed" and after.get(name) != "passed")
    wrong = [f"not a test: {file}" for file in files if not OF_TESTS.search(file)]
    wrong += ["there is no new test"] if not new else [f"a new test {end}: {name}" for name, end in new.items() if end != "passed"]
    wrong += [f"passed before and not now: {name}" for name in broken] + (["no test ran before the patch"] if not before else [])
    return {"files": files, "before": count(before), "after": count(after), "new": new, "wrong": wrong}


def tried(repository, commit, source, project, patch, out):
    if any(suite["runner"] not in (*VITEST, "node:test") for suite in project["suites"]):
        sys.exit(f"{repository}: its runner cannot be asked here")
    patch, out = os.path.abspath(patch), os.path.abspath(out)
    log = out + ".log"
    root, clean = built(repository, commit, source, project, log)
    before = ends(root, clean, project["suites"], "before", log)
    said = {"repository": repository, "commit": commit}
    listing = subprocess.run(["git", "apply", "--numstat", patch], cwd=root, capture_output=True, text=True)
    if listing.returncode or not step([], "apply", ["git", "apply", patch], 60, log, cwd=root):
        said["wrong"] = ["the patch does not apply: " + (listing.stderr.strip() or "see the log")]
    else:
        said.update(judge([line.split("\t")[2] for line in listing.stdout.splitlines()], before, ends(root, clean, project["suites"], "after", log)))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(said, f, indent=1)
    print(json.dumps({**said, "new": len(said.get("new", ()))}, indent=1))
    return not said["wrong"]


if __name__ == "__main__":
    sys.exit(0 if tried(sys.argv[1], listed(sys.argv[1])[0], f"https://github.com/{sys.argv[1]}", listed(sys.argv[1])[1], *sys.argv[2:4]) else 1)
