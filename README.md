# Open project tests

How many tests of well-known open projects need nothing but the code itself? If a test touches no network, no files, no processes and no
packages that cannot travel with it, it can run in a sandbox on any machine and on any system.

This repository counts them for twelve projects each in Python, TypeScript and Rust. The projects were taken by rank from public lists of
2026-12-22, by [rules](RULES.md) written before any list was opened.

## State

| Step | |
|---|---|
| The rules | signed 2026-12-22 |
| The lists and the thirty-six projects | done: [`lists`](lists), [`picks`](picks), with everything that was passed over and why |
| The projects' own tests, what each touches and the functions it enters | Python: done, [`results/Python`](results/Python). TypeScript: done, [`results/TypeScript`](results/TypeScript). Rust: two of twelve still run, [`results/Rust`](results/Rust) |
| Thirty tests of each project in the sandbox's own runtime, on one system | Python: done, [`results/Python-sandbox`](results/Python-sandbox). TypeScript: begins. Rust: every test that may fit was run, the numbers are in `results/Rust` |
| The same tests in the sandbox on Windows, Linux and macOS | not begun |

## What is here

| Path | |
|---|---|
| `RULES.md` | what is counted, how, and what the check will not say |
| `lists/` | the public lists as they came, with addresses, times and sha256 (`LISTS.json`) |
| `picks/` | a file a language: every project met, taken or passed over with its reason, and the commit it is studied at |
| `projects/` | how each project is installed, built and tested, from its own workflow |
| `probes/` | what watches a test while it runs: for pytest and for the runners of Node |
| `carrier/` | what goes into a program with a test, in place of the runner and of what a sandbox has not |
| `results/` | what came of it, a folder a project; `python tools/look.py results/<language>` sums it up |
| `tests/` | checks of all this on samples whose answers are known |
| `tools/lists.py`, `tools/pick.py` | fetch the lists and walk them; Python 3.9 or later and a signed-in `gh` |
| `tools/*_run.py`, `tools/*_pack.py` | run a project's tests, and make programs of them. **For GitHub's runners only:** they run strangers' code |
| `RUNS.md` | every run, those that do not count among them |

The projects' code is not kept here. It is fetched at the commits named in `picks/` and runs on GitHub's runners, in jobs that hold no
secret and may write nothing.

The code of this repository is under the MIT licence. The lists belong to those who publish them.
