"""A made-up project whose tests node runs, and four patches for it: a good one, one whose test fails, one that breaks a test, one that touches the code.

    python tests/check_node_patch.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
work = tempfile.mkdtemp()
os.environ["RUNNER_TEMP"] = work   # before the tools are read: they work there
sys.path.insert(0, os.path.join(HERE, "tools"))
import node_patch, node_tree, python_run

source, wrong = os.path.join(work, "source"), []
git = lambda *asked: subprocess.run(["git", "-c", "user.name=nobody", "-c", "user.email=nobody@example.com", "-c", "core.autocrlf=false", *asked], cwd=source, check=True, capture_output=True, text=True).stdout


def put(name, text):
    os.makedirs(os.path.dirname(os.path.join(source, name)), exist_ok=True)
    with open(os.path.join(source, name), "w", encoding="utf-8", newline="") as f:
        f.write(text)


def patch(name, *files):
    for file, text in files:
        put(file, text)
    git("add", "-A")
    with open(os.path.join(work, name), "w", encoding="utf-8", newline="") as f:
        f.write(git("diff", "--cached"))
    git("reset", "-q", "--hard")
    return os.path.join(work, name)


TEST = "import test from 'node:test'\nimport assert from 'node:assert'\nimport { twice } from '../src/twice.mjs'\n\ntest('two', () => assert.equal(twice(1), 2))\n"
put("src/twice.mjs", "export const twice = n => n * 2\n")
put("test/twice.test.mjs", TEST)
git("init", "-q", ".")
git("add", "-A")
git("commit", "-q", "-m", "one")
git("config", "uploadpack.allowAnySHA1InWant", "true")
commit = git("rev-parse", "HEAD").strip()
project = {"node": "26", "suites": [{"runner": "node:test", "command": "node --test \"test/*.test.mjs\""}]}
cases = {
    "good": (patch("good", ("test/twice.test.mjs", TEST + "test('six', () => assert.equal(twice(3), 6))\n")), []),
    "red": (patch("red", ("test/more.test.mjs", TEST.replace("'two'", "'seven'").replace("twice(1), 2", "twice(3), 7"))), ["a new test failed: test/more.test.mjs > seven"]),
    "breaks": (patch("breaks", ("test/twice.test.mjs", TEST.replace("twice(1), 2", "twice(1), 3") + "test('six', () => assert.equal(twice(3), 6))\n")), ["passed before and not now: test/twice.test.mjs > two"]),
    "code": (patch("code", ("src/twice.mjs", "export const twice = n => n + n\n"), ("test/twice.test.mjs", TEST + "test('six', () => assert.equal(twice(3), 6))\n")), ["not a test: src/twice.mjs"]),
}
for name, (file, must) in cases.items():
    node_patch.WORK = node_tree.WORK = python_run.WORK = os.path.join(work, "at-" + name)
    good, out = node_patch.tried("made/up", commit, "file://" + source.replace(os.sep, "/") if os.name != "nt" else source, project, file, os.path.join(work, name + ".json")), __import__("json").load(open(os.path.join(work, name + ".json")))
    if out["wrong"] != must or good != (not must) or name == "good" and out["new"] != {"test/twice.test.mjs > six": "passed"}:
        wrong.append(name)
        print("WRONG", name, out)
print("all is well" if not wrong else f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
