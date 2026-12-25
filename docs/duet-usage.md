# Sending small tasks to agy (for Duet)

Checked 2026-12-25 on the main laptop with agy 1.5.0. Run every command there
(from Duet: the gateway's terminal tool), as your own user.

## Which route

| Route | Use it for | You get |
|---|---|---|
| `scripts/run_job.py` (agy-mcp) | anything that edits a git repository | its own worktree and branch, a commit, an optional verify command; your checkout is not switched |
| plain `agy -p` | a question, a review, a throwaway folder | edits land directly in the folder you run it in |

## agy-mcp: send, check, fetch

Set these once per shell. Until the `agy-mcp-repair` pull request is merged and
`~/Documents/GITHUB PROJECTS/agy-mcp-public` is pulled:

```bash
D="$HOME/Documents/GITHUB PROJECTS/agy-mcp-repair-wt"; PY="$D/.venv/bin/python"
```

After the merge:

```bash
D="$HOME/Documents/GITHUB PROJECTS/agy-mcp-public"; PY="$HOME/.config/ai-stack/agymcp/venv/bin/python"
```

Send (returns at once; keep `nohup`, the sender must live as long as the job):

```bash
mkdir -p ~/agy-runs/t1 && nohup "$PY" "$D/scripts/run_job.py" send --repo "/path/to/repo" --title "Short title" --prompt "What to do, which files, 'change nothing else', 'do not run commands'" --out ~/agy-runs/t1 > ~/agy-runs/t1/send.log 2>&1 &
```

Add `--verify "pytest -q tests/test_x.py"` to have the wrapper test the result,
`--model gemini-helium-low` to spend less, `--max-minutes 40` for longer work
(default 20).

Check:

```bash
"$PY" "$D/scripts/run_job.py" check --out ~/agy-runs/t1
```

`queued` or `running` means wait. `done` is good. `needs_decision`,
`needs_review`, `timeout`, `failed` and `cancelled` mean read the result.

Fetch the result and the changed files:

```bash
"$PY" "$D/scripts/run_job.py" fetch --out ~/agy-runs/t1 | jq '{state, files_modified, branch, worktree_path, verify, response, error}'
git -C "/path/to/repo" diff HEAD...<branch>
```

Take the work by merging or cherry-picking `<branch>` yourself. Then remove the
job's worktree and branch (`worktree_path` is in the result):

```bash
git -C "/path/to/repo" worktree remove "<worktree_path>" && git -C "/path/to/repo" branch -d "<branch>"
```

The repository must be under `allowed_workdir_roots` in
`~/.config/agy-mcp/config.toml` (now your home folder). Jobs are stored in
`~/.local/state/agy-mcp-cli`, apart from the server dsh runs.

From an MCP client that has the server registered, the same flow is
`agy_start {repo_path, title, prompt}`, `agy_status {job_id}`,
`agy_result {job_id}`.

## Plain agy: send, check, fetch

```bash
mkdir -p ~/agy-runs; cd "/path/to/folder" && nohup ~/.local/bin/agy --mode accept-edits --output-format json --print-timeout 10m --model gemini-helium-medium -p "your task" > ~/agy-runs/q1.json 2> ~/agy-runs/q1.err &
jq -r .status ~/agy-runs/q1.json                              # empty while running, then SUCCESS or ERROR
jq -r '.response, .error' ~/agy-runs/q1.json; git status --short   # answer and changed files
```

## What to give it

Good: one small, well-described change with named files (a unit test, a README
section, a mechanical edit), where a test or a diff read settles whether it is
right. Two such jobs took about 50 s and 31k to 36k tokens each.

Only those two shapes have been tried on the current models. Keep design
decisions, cross-repository work and anything touching live services or secrets
with Claude.

## Limits and resets

`agy -p /usage --output-format json | jq -r .response` shows them and costs
nothing.

- One "Gemini Models" group (Helium and Hydrogen) with a 5-hour limit and a
  weekly limit. Cost follows tokens and model.
- On 2026-12-25 the weekly limit reset at **30 Dec 02:31 IST**. The 5-hour
  window then open ended at **18:35 IST**; the next one starts with later use,
  so read the time from `/usage`.
- The two small jobs cost about 0.5 to 0.6 % of the 5-hour limit and 0.13 to
  0.14 % of the weekly one each by agy-mcp's own measurement. `/usage` itself
  moved only 0.07 % (5-hour) across both jobs and one tiny prompt, so treat
  agy-mcp's figure as an upper one.
- The default login and `account-b` showed identical quota figures, so count
  them as one pool, not two.
- agy-mcp also caps itself at 20 jobs a day per job store (`daily_jobs_cap`).

## Failure modes

| You see | Cause | Do |
|---|---|---|
| `invalid model selection` | agy retired the model id | `agy models`; pass `--model`, then update `DEFAULT_MODEL` and `model_allowlist` |
| `model_not_allowed` | id missing from the server's allowlist | use a listed id. A server started before the merge lists only retired ids |
| `repo_path` refused | outside `allowed_workdir_roots`, or it is `$HOME`, or it tracks `.agents/` | move the work to a normal repository |
| verify refused or failing | command not in `verify_allowlist`, or the fresh worktree lacks the project's venv or modules | use a test that runs with system tools, or check by hand |
| `check` stays `running` and no sender process | the sender was killed; agy may still be running unsupervised | start any new `send` with the same `--state-dir`: a server start reconciles old jobs (not tried here) |
| `Authentication required` | the login expired | run `agy` in a terminal and sign in |
| quota error | a limit is used up | read the reset time from `/usage` |

agy has no OS sandbox here: it runs as you and can read what you can. Do not
point it at folders holding secrets.
