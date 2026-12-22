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

**2026-12-22, after the projects were taken and before any of them was run.** What was read for it: the projects' settings and their workflows,
no code and no test. Section 4 leaves these open:

- **The project's tests** are those its own workflow runs on Linux with the language's runner; where the workflow has several suites or apps, all
  of them. Tests in another language, tests that need a browser, linters, type checks, benchmarks and the tests of other projects downstream do not
  count. The newest released version of the language the workflow names is used. Coverage, repeats and parallel workers are left out: they change
  how a suite runs, not what it says.
- **It is run twice,** once as it is and once with the probe that watches it, and a test counts when it passes both times.
- **A touch in what a test shares with others** (a fixture of the module or the session) belongs to every test that uses it. What only the runner
  itself does belongs to none.
- **The clock and chance** are noted and keep no test out by themselves, for the sandbox has a clock and a random source of its own. Whether a test
  can live with those is seen when it is run there.
- **A function with a branch** has at least one condition, loop, `and`/`or`, handler of an exception or case of a match in its own body; what stands
  in a function inside it belongs to that one. Functions of the tests themselves do not count.
- **The packages from outside** of a test are those its file needs when it is loaded, with all that they need in turn, and those it enters. One whose
  import may fail without harm, because the code expects that, is noted apart and keeps no test out. The runner is not counted: section 6 says it has to
  be replaced.

**2026-12-22, before the thirty tests of each Python project were tried in the sandbox.** How a test becomes one program (section 4, point 4):

- **The program is the project's own pytest, given that one test.** The files the test opened when it ran alone on Python 3.14, the sandbox's version,
  travel in the program's text and are served from memory by the functions a program asks files with. Compiled modules stay behind; of a package that
  has one, all of its Python source travels, for that is where it keeps its other way. A test that does not pass alone on 3.14 does not fit.
- **What stays out:** plugins the suite passes without, unless the test needs their package; pytest's fault handler, its cache and its rewriting of `assert`.
- **It passes** when pytest says so of the test being set up, called and torn down. A task has 240,000,000,000 units of fuel and 2 GiB of memory, the most
  the sandbox gives, and a text of 8 million characters at most.
- **What the sandbox's Python lacks of Python's own library** (`zlib`, `ssl`, `mmap` and others) is missing for the test too, which then does not fit. Noted
  apart, outside the result: whether it passes with an empty module in the place of the missing one.
- **Also outside the result:** thirty tests whose only touch is files, read or written, tried the same way, for a program can carry those.
- *Seen before this note:* four tests of each project were tried while the packing was made, by the same draw. All four passed for idna, packaging,
  charset_normalizer, pyyaml, TheAlgorithms and ui-ux-pro-max-skill, two for awesome-llm-apps, none for requests, urllib3, cryptography and boto3, whose
  code does not load without `zlib`, `ssl`, sockets or its compiled part. Of markitdown no test may fit.

**2026-12-22, before any TypeScript project was run.** What was read for it: the projects' settings and workflows, and the first lines of three test files.

- **The project's tests** are, where no workflow of the project runs any, those of the script `test` in its settings (iptv). Runs in a browser, runs that only
  check types and freeCodeCamp's test of its lessons' content, which needs a browser, do not count.
- **Node is not in the sandbox.** Its modules that only compute (`assert`, `buffer`, `events`, `path`, `punycode`, `querystring`, `stream`, `string_decoder`,
  `timers`, `url`, `util`) exist as packages in the language and count as such; `os`, `tty` and `process` only answer about the machine. None of these keeps a
  test out. A call of any other module of Node does: `fs` as a file read or written, `net`, `http`, `dns` and their kin and `fetch` as network, and
  `crypto`, `zlib`, `vm`, `v8`, `async_hooks`, `readline`, `module` as "Node". Compiled add-ons and WebAssembly count as compiled code.
- **Whose doing a call is** decides the nearest code on the stack that is not Node's: the loading of modules and what the runner does belong to no test.
- **What is shared:** what a hook for all tests of a file does belongs to each of them. What happens while a file is being loaded is written down apart and
  keeps no test out, as with Python: the run in the sandbox settles it.
- **A function with a branch** has a condition, a loop, `&&`, `||`, `??`, a `catch` or a `case` of its own. A line put at its head into the project's sources, before
  the second run and before the project is built for it, says that it was entered; the first run is on the sources as they are.
- **The packages from outside** of a test are those that its file's imports lead to, followed by esbuild.

**2026-12-22, before any Rust project was run.** What was read for it: the projects' settings and workflows, no code and no test.

- **The project's tests** are the tests of its libraries, programs and test folders, with the widest choice of features its workflow tests on Linux; for a project
  without a workflow, those of a plain `cargo test`. The tests in its documentation are counted apart and not looked at: each is a program that only the
  documentation's own tool builds.
- **It is run twice:** all together as cargo runs them, then each passing test alone, under `strace`, built with coverage. The thread the harness of Rust starts for a
  test, what the system reads to start a program, and a look whether a file exists keep no test out.
- **A function with a branch** has an `if`, `match`, loop, `let … else`, `&&` or `||` of its own; `?` is not one. Functions made by macros are not seen.
- **The module** is what cargo builds for `wasm32-wasip1` from the same features, small (`opt-level = "s"`, no debug information, no symbols). A test may fit when it touches
  nothing and stands in a module of 8 MiB at most. A project whose tests do not build for that target has none that may fit, and is counted so.
- **It fits** when it passes alone in the sandbox. A test that must panic does not, for a panic ends the program there.

**2026-12-22, after four Rust projects were tried and before the other eight.** Seen before this note: getrandom and bitflags build for the sandbox and all but one test
of each may fit; hashbrown does not build, for its `criterion`, a tool for benchmarks no test needs, refuses the target. By the note above it has none that may fit, and that
stands. **Noted apart, outside the result:** whether the tests build and pass there without the packages for tests alone that do not compile for the target, or that need
such a package in their turn.

**2026-12-22, before the thirty tests of each TypeScript project were tried in the sandbox.** How a test becomes one program (section 4, point 4):

- **The program is the test's file with all it imports,** put together by esbuild after the project was installed and built as its own workflow does, and told which one
  test to run. What `ts-node` compiles for the project is compiled by the project's own TypeScript with its own settings, into CommonJS. The variables the suite is
  started with travel with it; so do the snapshots the file keeps.
- **The runner is replaced by something small,** as section 6 expected. A file for vitest gets vitest's own packages for collecting, running, expecting, spying and snapshots
  (4.1.11) without its server and workers; a file for ubq gets ubq itself; mocha, uvu and `node:test` get a small runner of our own that knows suites, hooks and
  how a test says that it is done. `vi.mock`, `vi.resetModules` and the like need vitest's own loader of modules and fail.
- **The modules of Node that only compute** come from packages (unenv, readable-stream, events) or from this repository, as do the names of the web that QuickJS has not
  (core-js, event-target-shim and our own `TextDecoder`, timers and `Blob`). Every other module of Node is there by name and fails when it is called, also while the file is
  being loaded.
- **A page is not carried.** A file that asks vitest for jsdom or its like, as tests of React's components do, finds no `document` and fails: those packages lean on Node's own modules.
- **Limits of time are lifted,** the test's own among them, for they say how fast a machine is. The sandbox's fuel is the limit, the same 240,000,000,000 units, with 2 GiB
  of memory and 8 million characters of text.
- **It passes** when the runner says so of the test with its hooks. It is found by its name, or by its place in the file where a runner of another version writes values into
  names otherwise. A test that the file has under the same name in two of vitest's projects runs once, with vitest's plain settings.
- *Seen before this note:* four tests of each project, by the same draw, several times over while the packing was made. At the last look before it all four passed for zod,
  entities, js-yaml, iptv and iconv-lite, three for postcss (the fourth's file reads a folder while it is loaded), two for tech-interview-handbook (`vi.resetModules`); ajv,
  minimatch, lru-cache and freeCodeCamp had not got through yet. TradingAgents has no tests.
- *Added the same day at 07:45 UTC, still before the thirty were drawn:* **what ubq keeps in files is not carried.** ubq in a place without files has no `assert.snapshot` and no
  `mockImport`; a test with either does not fit, though a sandbox could run it with more work on the runner. vitest's snapshots are carried. Three of the four tests passed for minimatch
  and three for lru-cache by then, one for ajv (two ask Node's `module` to make a module at run time, one overflows QuickJS's stack).

**2026-12-22, before the thirty tests of each TypeScript project were tried.** How the share that fits is applied to the functions (section 4, points 4 and 5), which was left open. Python's
numbers were known when this was written.

- **The measure of a project** is the functions entered by the tests that may fit, times the share of the drawn tests that fit, out of all that passing tests enter. This is the
  careful side: a function that many tests enter needs only one of them. The interval is Wilson's, 95%, of that share. Where every test that may fit was run, the functions are those of the
  tests that fit, and nothing is estimated.
- **A project without tests, or that does not run,** stays in the count (section 2) and counts as none. One whose tests pass and enter no function with a branch has no share: the
  median is given without it, and with it counted as none.
- **A test runs in the sandbox's own runtime on one system first.** Only what passes there goes on to Windows, Linux and macOS; what does not pass there does not fit.
- **On that one system it finds what Verify's sandbox would give it:** the same runtime, fuel and memory, a clock that begins at nought and moves only when the program waits, and
  no list of a folder's files. Python's thirty and the Rust modules had been run before with a real clock; the Rust modules are run again with this one, and Python's meet it in Verify itself.

**2026-12-22, before any test was given to Verify itself.** How the three systems are covered (section 4, point 4), which was left open:

- **Verify chooses the machine, not the one who asks.** With integrity sampling of 100% it runs every task on two machines, compares what they say, and names the system of each run and the fuel it took.
  A test that has not been on all three systems after a run goes into the next one, until it has (`tools/systems.py`).
- **A test fits** when it passes on all three. One failure is enough for it not to fit. A machine that could not run a task says nothing of the test.
- **Noted apart, outside the result:** whether the fuel is the same on every system. It should be, to the unit.
- What passed is taken as it was packed for the trial: the same program text or module, the same arguments, the same expected output.

**2026-12-22, 08:02 UTC, after the first run in Verify.** One test of each Python and Rust project that has one went first, 13 in all, each on Windows and on macOS. Nothing was
changed for what it showed, so it counts with the runs that follow.

- Twelve passed on both, with the same fuel to the unit.
- The thirteenth, rand's, was refused: Verify takes no module with a function larger than 128 KiB, and the largest of rand's test program has 218 KB. The trial outside Verify knows
  no such bound, and it is not taught it: this is what the step is for. All 29 of rand's drawn tests stand in that one program. No other drawn Rust program passes a bound of Verify's on
  the size of its functions or on how many functions, types, imports and exports it has.

**2026-12-22, 08:16 UTC, after Python's result was known and before what follows was run.** A second number for Python, noted apart. The result stays the one that was measured by the rules
signed before it: 25%.

- **Why.** The tests that touch nothing the sandbox lacks reach a median of 70% of Python's functions, and the result is 25%, because requests, urllib3 and boto3 do not load at all: the sandbox's
  Python has no `zlib` and no `_ssl`, and its sockets lack names. An empty module in their place did not help, for urllib3 asks `ssl` its version while it is being loaded. TypeScript's programs
  carry stand-ins for Node's modules from the first note on, Python's carry none, so the two results are not measured alike.
- **The stand-ins** (`carrier/python`) travel in the test's own program, and nothing of the sandbox is changed: `zlib` in plain Python, which reads what the real one writes and writes what the real
  one reads; `_ssl` with the numbers of the Python that packs the test and contexts that can be made, set and asked, but never connect; of `_socket` only the names that are missing, which know
  addresses in numbers and no host by name. `tests/check_python_stand_ins.py` holds them against the real ones.
- **What is run:** the same thirty tests of each project, by the same draw. A test that does not pass as before is tried once more with the stand-ins, and with an empty module in the place of any
  other that is missing.
- **What it says and does not say:** how far Python would come if a task brought these three with it. It takes no part in the medians of the result.

**2026-12-22, 14:36 UTC, after the runs in Verify.** What came of it, and how the tests came to all three systems. Nothing in what counts was changed on the way.

- **555 of the 584 drawn tests that had passed on one system pass on all three,** in every run, with the same fuel to the unit. The other 29 are rand's and stand in the one program that is refused.
  By the rule above they do not fit, and rand goes from 100% to 0%.
- **How they came there.** One machine of the seven has macOS, and which machines a task goes to is Verify's to say. A test that lacked a system went into the next taskset, as the note before
  the runs has it. From the seventh taskset on it stood there several times over, as often as filled the taskset up: a copy is a task of its own, so more machines take one. A test counts once however
  often it ran, and one failure among its copies would have been a failure of the test. There was none.
- **What rand's refusal says.** It is of the program cargo makes of all its tests together, for size and with nothing left out. Whether another way of building it passes was not tried: the packing was
  fixed before the run.

**2026-12-22, after the end: `tools/node_mark.cjs` counted some functions of TypeScript that have no branch of their own.** One that only holds another function
with a branch, declared as a statement of its body, was taken to have one: 97 of the 5,044 functions of the twelve projects, 62 of them zod's. Computed again without them, the median
is 66.67% as before; that of the eight by downloads 86.46% for 86.47%, that of the four by stars 44.16% for 44.19%. The results are left as they were made, and so is the tool.
