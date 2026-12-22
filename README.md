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
| The projects' own tests, what each touches and the functions it enters | Python: done, [`results/Python`](results/Python). TypeScript: done, [`results/TypeScript`](results/TypeScript). Rust: done, [`results/Rust`](results/Rust) |
| Thirty tests of each project in the sandbox's own runtime, on one system | Python: done, [`results/Python-sandbox`](results/Python-sandbox). TypeScript: done, [`results/TypeScript-sandbox`](results/TypeScript-sandbox). Rust: every test that may fit was run, the numbers are in `results/Rust`; clash-verge-rev runs once more, with the sandbox's clock |
| The same tests in the sandbox on Windows, Linux and macOS | begun: 13 of 555, of which 12 pass on Windows and on macOS and rand's is refused (RULES.md, section 7) |

The measure so far: of the functions with a branch that a project's passing tests enter, the share entered by tests that fit the sandbox. The median of the twelve,
before the three systems (`python tools/fits.py <language>` gives every project, with its interval):

| | All twelve | The eight by downloads | The four by stars |
|---|---|---|---|
| Python | 25% | 22% | 29% |
| TypeScript | 67% | 86% | 44% |
| Rust | 12% | 75% | 6% |

Rust's is the median of the eleven projects with a share: thiserror's tests enter no function with a branch. Counted as none, it brings the twelve to 6% and the eight
to 38%. The eight are far apart: four at 75% or more, three at 0%.

**Noted apart, Python with stand-ins:** the same tests, with `zlib`, `ssl` and the missing names of sockets brought along by the test's own program (`carrier/python`; RULES.md,
section 7), give 48% for the twelve, 57% for the eight and 29% for the four. requests goes from 0% to 70%, nothing else moves: cryptography, markitdown and urllib3's tests need compiled
packages, boto3 needs `multiprocessing`. `python tools/fits.py Python --stand-ins` gives every project. The result stays 25%.

What keeps tests out of the sandbox is mostly not what they test. Python's lacks `zlib`, `ssl` and sockets, and the HTTP family does not load without them. TypeScript's tests want a page,
or a runner that swaps modules under them. syn, hashbrown and base64 in Rust ask, for their
tests alone, for a package that does not compile for WebAssembly.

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
