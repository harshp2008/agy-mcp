# Can agy-mcp send a small task to agy and get the result back today?

Status: current
Audience: maintainers, users, orchestrators

Work item `agy-mcp-repair`, 2026-12-25, started 13:33 IST, ended 13:57 IST.
Commands for daily use are in [docs/duet-usage.md](../../docs/duet-usage.md).

## Question

Does one flow work with the installed `agy`: send a task with a working folder,
poll it, read the result and the changed files?

## Method

| Item | Value |
|---|---|
| Laptop | `harsh` (main): Intel Core Ultra 7 155H, 22 threads, 22 GiB RAM |
| System | Ubuntu 24.04.5 LTS, GNOME Shell 46.0, kernel 7.0.0-56-generic |
| Tools | agy 1.5.0, Python 3.12.3, git 2.43.0, ruff 0.17.8, uv 0.13.5, mcp 1.30.0 (installed server) |
| Repository | `harshp2008/agy-mcp`, branch `agy-mcp-repair`, base `f93204b` |
| Load | 1-minute load 2.5 to 9.7 (the peak during the final test run), 13 `claude` processes; durations are incidental, not benchmarks |

Real `agy` runs were part of the task (AGENTS rule 4). Jobs ran in a throwaway
clone under `/tmp/w11c-sandbox.*` with its own config and state directory. The
main checkout, the live config, the live state directory and the server run by
dsh were not changed.

## Result

Before the fix, no job could run with default arguments:
`agy --model gemini-3.8-flash-medium` exits 1 with `invalid model selection`.
`agy models` lists only `gemini-helium-*` and `gemini-4-hydrogen-*`. Sign-in
worked for both logins.

After the fix, two real jobs through `scripts/run_job.py`:

| Job | Task | State | Files | Seconds | Tokens | Verify | 5-hour / weekly points |
|---|---|---|---|---|---|---|---|
| 1 | unit test for `mask_email` | done | 1 | 51.41 | 36285 | not asked; the 3 tests passed when run by hand | 0.58 / 0.14 |
| 2 | README section plus a test | done | 2 | 50.22 | 30826 | passed, rc 0 | 0.50 / 0.13 |

Quota: one group, "Gemini Models", with a weekly limit (reset
2026-12-29T21:01:01Z) and a 5-hour limit (first window reset
2026-12-25T13:05:05Z). Both logins reported identical fractions and reset times.

Tests after the change: 2097 passed, 0 failed, 0 skipped
(`pytest -q -n 4`). Draft pull request: https://github.com/harshp2008/agy-mcp/pull/2; its CI (ruff and
pytest) passed.

## Bugs

| Bug | State |
|---|---|
| Default model and default allowlist held only retired ids, so every job failed | fixed (D118) |
| `test_no_eligible_account_is_a_clear_error` pinned a reset of 2026-11-08 and failed after that date | fixed |
| The server dsh runs is an editable install of the main checkout: it allows only retired ids until this branch is merged, pulled and the server restarted | open, needs the owner |
| `usage_cost` per job (0.5 points of the 5-hour limit) is far above what `/usage` moved across one tiny prompt and both jobs (0.07 points) | open, not investigated |
| `model_resolved` is null for the new ids | open, not investigated |
| The status envelope has no worktree path; `run_job.py` adds it to its own result | open, minor |

## Choices

| Choice | Why | Undo |
|---|---|---|
| Default `gemini-helium-medium` | Helium is what agy picks with no `--model` (at high); medium spends less | change `DEFAULT_MODEL` |
| Keep the retired ids in the allowlist | stored jobs and tests use them | delete the four lines in `config.py` |
| Add `scripts/run_job.py` | no MCP client here has the server registered, so there was no command to send a task with | `git revert 472786f` |
| Its state directory is separate | it never shares a job store with the running server; the two also do not share job caps | pass `--state-dir` |
| Update the pinned default in two snapshot fixtures and `test_config.py` | the default changed on purpose (AGENTS rule 3: stated here) | revert with the fix commit |
| This record lives here, not in a new `docs/experiments/` | this is the repository's experiment folder | move the file and its index row |

Revert all of it: `git revert` the commits of `agy-mcp-repair`, or close the
pull request unmerged.

## Done / To do

Done: CLI and login check; model fix; date-bound test; shell route; two real
jobs; howto. Not tried: `agy_resume`, `agy_cancel`, a long job, the
`gemini-4-hydrogen` models, `run_job.py` with the live config, a shell command
run by plain `agy -p`. Not run: the AST baseline gate (the behaviour change is
intended and it is not a CI step).

## Conclusion

The flow works once the default model is current (D118). agy suits small,
checkable edits; the result still needs a read before merging.

## Evidence

| Claim | Repo file and line or report path |
|---|---|
| Job 1 figures | `docs/reports/agy-worker-repair/run1.json` |
| Job 2 figures | `docs/reports/agy-worker-repair/run2.json` |
| Default model constant | `src/agy_mcp/config.py` (`DEFAULT_MODEL`) |
| Current ids | `tests/test_default_model.py` |

The model error, the quota readings and the test totals were read from command
output during the run and were not saved as files.

## How to reproduce

`scripts/run_job.py send` as shown in [docs/duet-usage.md](../../docs/duet-usage.md);
`agy models`; `agy -p /usage --output-format json`.

## Sources

- `scripts/run_job.py`
- `src/agy_mcp/config.py`
- `tests/test_default_model.py`
- `tests/test_run_job.py`
- `tests/test_accounts_wiring.py`
- `docs/reports/agy-worker-repair/run1.json`
- `docs/reports/agy-worker-repair/run2.json`
