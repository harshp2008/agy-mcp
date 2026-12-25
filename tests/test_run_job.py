"""scripts/run_job.py drives one job through a real server process with the fake agy."""

import json
import subprocess
import sys
from pathlib import Path

from tests.helpers.make_repo import make_repo

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "run_job.py"
FAKE_AGY = ROOT / "tests" / "fake_agy" / "agy"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=120
    )


def _send(tmp_path: Path, *extra: str) -> subprocess.CompletedProcess:
    config = tmp_path / "config.toml"
    config.write_text(f'allowed_workdir_roots = ["{tmp_path}"]\n', encoding="utf-8")
    repo = make_repo(tmp_path / "repo")
    return _run(
        "send",
        "--repo", str(repo),
        "--title", "fake job",
        "--prompt", "do the thing",
        "--out", str(tmp_path / "out"),
        "--config", str(config),
        "--state-dir", str(tmp_path / "state"),
        "--agy", str(FAKE_AGY),
        *extra,
    )  # fmt: skip


def test_send_check_fetch(tmp_path: Path) -> None:
    sent = _send(tmp_path)
    assert sent.returncode == 0, sent.stdout + sent.stderr

    checked = json.loads(_run("check", "--out", str(tmp_path / "out")).stdout)
    assert checked["state"] == "done"

    fetched = json.loads(_run("fetch", "--out", str(tmp_path / "out")).stdout)
    assert fetched["job_id"] == checked["job_id"]
    assert Path(fetched["worktree_path"]).is_dir()


def test_refused_start_is_reported(tmp_path: Path) -> None:
    sent = _send(tmp_path, "--model", "nope")
    assert sent.returncode == 1
    fetched = json.loads(_run("fetch", "--out", str(tmp_path / "out")).stdout)
    assert fetched["state"] == "failed"
    assert "model_not_allowed" in json.dumps(fetched["error"])


def test_check_before_send_says_so(tmp_path: Path) -> None:
    checked = _run("check", "--out", str(tmp_path))
    assert checked.returncode == 1
    assert "no status.json yet" in checked.stderr
