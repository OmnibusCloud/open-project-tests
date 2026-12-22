"""Packs the sample project in tests/node_pack_sample under each runner, runs its tests in the sandbox's QuickJS and compares how they end with how they must.
Needs Node 24 or later, npm, wasmtime, the packages of packages/node.json in the folder TOOLS, and the sandbox's files. Runs on GitHub's Linux.

    python tests/check_node_pack.py <runtime folder>"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import node_pack, sandbox

GOOD, BAD = ["adds", "waits", "in order", "its own clock", "bytes", "web", "its place"], ["wrong", "throws later", "reads"]
RUNNERS = {   # runner, and a word when there are two of it -> (its file, how it joins names, tests that pass, tests that must not)
    "vitest": ("test/vitest.test.ts", "cases > ", GOOD + ["another name", "1 and 2", "hook", "spies", "a clock", "a snapshot in line", "a snapshot", "counts", "slow", "same"], BAD + ["2 and 5", "a wrong snapshot in line", "a wrong snapshot", "counts wrong", "same #2"]),
    "mocha": ("test/mocha.spec.ts", "cases ", GOOD + ["hook", "calls back", "same"], BAD + ["calls back wrong", "same #2"]),
    "mocha by ts-node": ("test/interop.spec.ts", "interop ", ["calls it", "finds it"], ["calls it wrong"]),
    "node:test": ("test/node.test.mjs", "cases > ", GOOD + ["hook", "same", "<around > inside"], BAD + ["same #2", "<around > inside wrong"]),
    "uvu": ("test/uvu.test.ts", "", GOOD + ["same", "second > hook", "test/uvu.test.ts > adds"], BAD + ["same #2", "test/uvu.test.ts > wrong"]),
    "ubq": ("test/ubq.test.ts", "cases > ", GOOD + ["hook", "spies", "slow"], BAD + ["nothing said"]),
}
work = tempfile.mkdtemp()
root, log, steps = os.path.join(work, "project"), os.path.join(work, "log.txt"), []
shutil.copytree(os.path.join(HERE, "tests", "node_pack_sample"), root)
subprocess.run(["npm", "install", "-s", "--no-fund", "--no-audit"], cwd=root, check=True)
quickjs, wrong, count, told = sandbox.quickjs(sys.argv[1]), 0, 0, []
programs = node_pack.packed([{"file": file, "runner": runner.split()[0], "env": {"ASKED": "yes"}, **({"tsconfig": "tsconfig.json"} if "ts-node" in runner else {})} for runner, (file, *_) in RUNNERS.items()], root, os.path.join(work, "programs"), steps, log, dict(os.environ))
for (runner, (file, above, good, bad)), program in zip(RUNNERS.items(), programs):
    if "error" in program:
        wrong += 1
        print("WRONG", runner, program["error"], open(log, encoding="utf-8", errors="replace").read()[-1500:])
        continue
    names = [(n, True) for n in good] + [(n, False) for n in bad + ["not there"]]
    rows = sandbox.each(lambda n: node_pack.tried(0, {"id": f"{file} > " + (n[0][1:] if n[0][0] == "<" else above + n[0]), "place": "0/24" if n[0] == "another name" else "0/0"}, program, quickjs)[0], names)
    for (name, must), row in zip(names, rows):
        count += 1
        if row["passed"] != must:
            wrong += 1
            same = row["err"] in told
            told.append(row["err"])
            print("WRONG", runner, "-", name, row["trap"], repr(row["said"]), "as before" if same else row["err"][-900:])
    print(f"{runner} is looked at: {len(program['text']):,} characters, {row['fuel'] / 1e9:.1f}e9 units for the last")
print(f"all {count} as expected" if not wrong else f"{wrong} WRONG")
sys.exit(wrong > 0)
