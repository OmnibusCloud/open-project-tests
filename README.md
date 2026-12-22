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
| The projects' own tests, run once as their authors mean it | begins |
| What each test touches, and the functions it enters | not begun |
| A sample run in the sandbox on Windows, Linux and macOS | not begun |

## What is here

| Path | |
|---|---|
| `RULES.md` | what is counted, how, and what the check will not say |
| `lists/` | the public lists as they came, with addresses, times and sha256 (`LISTS.json`) |
| `picks/` | a file a language: every project met, taken or passed over with its reason, and the commit it is studied at |
| `tools/lists.py`, `tools/pick.py` | fetch the lists and walk them; Python 3.9 or later and a signed-in `gh` |

The projects' code is not kept here. It is fetched at the commits named in `picks/` and runs on GitHub's runners, in jobs that hold no
secret and may write nothing.

The code of this repository is under the MIT licence. The lists belong to those who publish them.
