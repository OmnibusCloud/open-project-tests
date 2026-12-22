# How much of open Python, TypeScript and Rust fits a sandbox: the rules

**Status: signed on 2026-12-22**, before any list or project was opened. From here on every change is a dated note in section 7, written before
what it concerns. No language model is asked anything in this check.

## 1. The question

Of the tests and functions of real projects, how many could run in a sandbox that gives a program nothing but itself, on any machine and any
of three systems, and what keeps the others out?

The sandbox is [Verify](https://github.com/OmnibusCloud/Controllers/tree/main/Verify), a controller of OmnibusCloud that runs a program in
WebAssembly. It has no packages from outside (Python has numpy and sympy), no Node (JavaScript runs in QuickJS), no other files beside the
program, no writing of files, no network, no processes and no threads.

## 2. Which projects

Twelve for each language, taken by rank and never by hand:

- **Eight by downloads**, from the top of a public list as it stands on the day of the signature:
  [top-pypi-packages](https://github.com/hugovk/top-pypi-packages) for Python, `npmTopDownloads` of
  [npm-high-impact](https://github.com/wooorm/npm-high-impact) for TypeScript, crates.io sorted by recent downloads for Rust.
- **Four by stars** on GitHub among the repositories whose language it is, those already taken passed over. The lists of downloads are full of
  small libraries that need nothing, which is the easy case; the stars bring larger things and applications.

A list is walked from its top, and a project is taken when all of this holds, read from the registry and from GitHub's API alone:

1. Its repository is public on GitHub, is not archived, has a licence approved by the OSI and a commit in the last 24 months.
2. GitHub names the language first for it.
3. It holds between 100 KB and 5 MB of that language: smaller has nothing to study, larger takes the check's whole time for itself.
4. Its repository is not taken yet, and its owner has fewer than two in the group.

**What was passed over is listed with its reason.** A project that does not build, or has no tests a runner can list, stays in the count as
"does not run" and is not replaced. The lists are kept beside the results with their dates and sha256.

*What is known before:* whoever walks the list knows many of these projects by name and from memory. That is why rank decides.

## 3. Where a stranger's code runs

Downloading, building and testing happen on GitHub's runners or in Verify's sandbox, never on our own computers.

## 4. What is counted

1. **Today:** each project's tests as its own runner lists them, run once there as its authors mean it. Only tests that pass count from here on.
2. **What each test touches**, seen while it runs: packages from outside, files written, files read beside the program, network, processes, threads,
   the clock and chance. For Rust: whether the tests compile to `wasm32-wasip1`, and how large the module is against Verify's 8 MiB.
3. **May fit:** a test that touches nothing Verify lacks. A package from outside keeps a test out unless it is source in the same language that
   itself touches nothing, so that it can be put into the program.
4. **Fits:** 30 tests of each project drawn among those that may fit (seed 20261218, all when fewer) are really run in Verify on Windows, on
   Linux and on macOS. A test fits when it passes on all three. The share of the drawn that fit is applied to the rest, with its interval.
5. **Functions:** those with a branch that a fitting test enters, out of those with a branch that any passing test enters. It is the measure
   that counts: a tool that studies code by its tests studies functions.

Reported by project, then the median of the language, the eight and the four apart. For the others: what kept them out, counted by its first reason.

## 5. What it will not say

- Nothing about how good those tests are: that is a round with a model.
- Nothing about projects larger than 5 MB, or outside GitHub.
- A test that fits can still be slow in the sandbox. The times are reported and decide nothing here.

## 6. What we expect, written down so that it can be wrong

TypeScript has the best chance, its libraries being small and their tests mostly plain calls. For Python `pytest` itself and its fixtures have to be
replaced by something small. Rust we expect under 20%, for the threads of its test runner and the size of its modules.

## 7. Notes after the sign-off

**2026-12-22, before any list was opened.** Section 2 names what is read, not where. It is read here:

- **The order.** The eight by downloads are taken first, then the four by stars. "The group" of point 4 is the language's twelve.
- **The day of the lists** is 2026-12-22. The files as they came are kept with their sha256.
- **The repository** of a package is the GitHub repository its registry names: for PyPI the link called source, repository, code or GitHub, then
  the home page, then any other link; for npm the field `repository`; for crates.io the same, then the home page. A package that names none is
  passed over. A repository that moved counts under its present name.
- **Language and size** are GitHub's own count of bytes by language: the largest is the first; 100 KB is 100,000 bytes, 5 MB is 5,000,000.
- **The licence** is the SPDX name GitHub gives. Where it gives none, it is the registry's own expression, if that is one of SPDX. Approved by the OSI
  is what the SPDX list marks so; of a choice ("OR") one is enough, of a sum ("AND") all are needed.
- **The last commit** is the newest one of the default branch; 24 months are counted back from 2026-12-22.
- **The stars** are GitHub's search for the language, sorted by stars, forks left out as the search leaves them out.

Known before the lists were opened, and left as it is: near the top by stars stand collections of links and of lessons. If one meets the
four conditions it is taken, and counts as "does not run" when it has no tests.
