# The runs, those that do not count among them

| When (UTC) | What | Counts |
|---|---|---|
| 2026-12-22 05:53 and 05:55 | the twelve Python projects, probe of `7541d5e` | **No.** The probe took a conftest beside a test for the test's own need, kept tests out for compiled parts their packages can do without, and did not see compiled modules that have no file of their own. Seven projects ran on Python 3.14 though their workflows name 3.15, against the rules' note. boto3 was not installed (its requirements need pip, not uv), TheAlgorithms needs 3.15 to be read at all, and one app of awesome-llm-apps was not installed itself. All three faults of the probe have a case in `tests/` now |
| 2026-12-22 06:05 | the twelve Python projects, probe of `aa6695f`, run 50986939862 | yes: `results/Python` |
