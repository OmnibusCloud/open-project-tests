# The runs, those that do not count among them

| When (UTC) | What | Counts |
|---|---|---|
| 2026-12-22 05:53 and 05:55 | the twelve Python projects, probe of `7541d5e` | **No.** The probe took a conftest beside a test for the test's own need, kept tests out for compiled parts their packages can do without, and did not see compiled modules that have no file of their own. Seven projects ran on Python 3.14 though their workflows name 3.15, against the rules' note. boto3 was not installed (its requirements need pip, not uv), TheAlgorithms needs 3.15 to be read at all, and one app of awesome-llm-apps was not installed itself. All three faults of the probe have a case in `tests/` now |
| 2026-12-22 06:05 | the twelve Python projects, probe of `aa6695f`, run 50986939862 | yes: `results/Python` |
| 2026-12-22 06:31 and 06:33 | four tests of cryptography, requests, urllib3 and boto3 in the sandbox's Python, runs 50991033346 and 50991350220 | **No.** Trials while the packing was made; RULES.md, section 7, says what was seen |
| 2026-12-22 06:36 | the twelve Python projects in the sandbox's Python, runs 50991934992 and 50991940211 | **No.** Superseded by the next two |
| 2026-12-22 06:42 | the same: thirty tests that may fit, and thirty whose only touch is files, runs 50992796966 and 50992803149 | yes: `results/Python-sandbox` |
| 2026-12-22 06:42 | the twelve TypeScript projects, run 50992791565 | yes: `results/TypeScript`, all but two. **zod no:** its settings check types beside the tests, which are no tests. **postcss no:** the names uvu gives its files were not joined to their folder, so that no import was followed |
| 2026-12-22 06:54 | zod alone, run 50994761419 | yes |
| 2026-12-22 07:11 | postcss alone, run 50997598525 | yes |
| 2026-12-22 06:49 | hashbrown, getrandom, bitflags and rust-base64, run 50994042009 | **No.** Run again with the others |
| 2026-12-22 06:54 | the twelve Rust projects, run 50994755466 | getrandom, bitflags, thiserror, rust-base64 and tauri yes: `results/Rust`. **The others no:** programs without a library showed no tests (clash-verge-rev, vaultwarden), packages left out for one try stayed left out in the next, and the build for rand and RustCrypto/utils did not end as it should |
| 2026-12-22 07:05 | rand, vaultwarden, RustCrypto/utils and hashbrown, run 50996507797 | rand and vaultwarden yes. **The other two no:** what cargo builds for the machine itself was taken for a module |
| 2026-12-22 07:09 | syn, ripgrep, clash-verge-rev, RustCrypto/utils and hashbrown, run 50997295008 | yes. **clash-verge-rev no:** it was not built as its workflow builds it, the app with all its features and every other crate by itself |
| 2026-12-22 07:28 | clash-verge-rev alone, run 51000379160 | yes: `results/Rust`. It began before the sandbox had Verify's clock, so it runs once more, as the others did |
| 2026-12-22 07:37 | getrandom, rand, bitflags, thiserror, RustCrypto/utils and ripgrep once more, now with the sandbox's clock (RULES.md, section 7), run 51001969030 | yes: `results/Rust`, in the place of the earlier ones. Two tests of ripgrep that fitted before expect a search to take some time and do not fit any more; no measure changed |
| 2026-12-22 07:09 to 07:46 | four tests of each TypeScript project in the sandbox's QuickJS, runs 50997207815, 50997604417, 50997918295, 50998295754, 50998398926, 50998663868, 50999398625, 51000165929, 51001831128, 51002267217, 51002551816 and 51003041062 | **No.** Trials while the packing was made; RULES.md, section 7, says what was seen |
| 2026-12-22 07:45 | thirty tests of each TypeScript project that may fit, by the draw of the rules, run 51003369358 | yes: `results/TypeScript-sandbox` |
| 2026-12-22 08:00 | one drawn test of each Python and Rust project in Verify, each on two machines, job 01a29cc4-a8f8-7de5-9f10-b2c9e60aa3e1 | yes, as the first of the runs over three systems: Windows and macOS |
| 2026-12-22 08:16 | the thirty tests of each Python project once more, and with the stand-ins what does not pass, run 51008773015 | noted apart: `results/Python-stand-ins`. Without the stand-ins every test ended as in `results/Python-sandbox` |
| 2026-12-22 07:58 | clash-verge-rev once more, with the sandbox's clock, run 51005486586 | yes: `results/Rust`, in the place of the earlier one; the same 29 of 30 tests fit |
