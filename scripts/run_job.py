#!/usr/bin/env python3
"""Run one agy-mcp job from a shell, for callers with no MCP client.

``send`` starts a private server, starts the job, follows it and writes the
result to ``<out>/result.json``. It must stay alive until the job ends: the
server supervises the job (deadline, audit, commit, verify) only while it runs.
``check`` and ``fetch`` read the files ``send`` wrote and start nothing.

The state directory defaults to ``~/.local/state/agy-mcp-cli`` so that this never
shares a job store with a server that an MCP client is already running.
"""

import argparse
import asyncio
import json
import os
import shutil
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ACTIVE_STATES = {"queued", "running"}


def _write(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


async def _call(session: ClientSession, tool: str, **arguments) -> dict:
    result = await session.call_tool(tool, arguments)
    text = "".join(getattr(part, "text", "") for part in result.content)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"error": text}


async def _send(args: argparse.Namespace) -> int:
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    agy = args.agy or shutil.which("agy") or str(Path.home() / ".local/bin/agy")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agy_mcp", "--agy-binary", agy]
        + ["--config", str(Path(args.config).expanduser())]
        + ["--state-dir", str(Path(args.state_dir).expanduser())],
        env=env,
    )
    start = {
        "repo_path": str(Path(args.repo).expanduser().resolve()),
        "title": args.title,
        "prompt": args.prompt,
        "max_minutes": args.max_minutes,
    }
    for key in ("model", "verify"):
        if getattr(args, key):
            start[key] = getattr(args, key)

    with open(out / "server.log", "a", encoding="utf-8") as log:
        async with stdio_client(server, errlog=log) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                status = await _call(session, "agy_start", **start)
                job_id = status.get("job_id")
                if not job_id or status.get("error"):
                    _write(out / "result.json", status)
                    print(json.dumps(status), file=sys.stderr)
                    return 1
                while status.get("state") in ACTIVE_STATES:
                    _write(out / "status.json", status)
                    await asyncio.sleep(5)
                    status = await _call(session, "agy_wait", job_id=job_id, seconds=30)
                _write(out / "status.json", status)
                result = await _call(session, "agy_result", job_id=job_id)
                # The job worktree is kept until agy_cleanup; say where it is.
                work = Path(args.state_dir).expanduser() / "jobs" / job_id / "work"
                result["worktree_path"] = str(work)
                _write(out / "result.json", result)
    print(f"{job_id} {status.get('state')} -> {out / 'result.json'}")
    return 0 if status.get("state") == "done" else 2


def _show(args: argparse.Namespace) -> int:
    name = "status.json" if args.command == "check" else "result.json"
    path = Path(args.out).expanduser() / name
    if not path.is_file():
        print(f"no {name} yet in {path.parent}", file=sys.stderr)
        return 1
    data = json.loads(path.read_text(encoding="utf-8"))
    if args.command == "check":
        data = {k: data.get(k) for k in ("job_id", "state", "branch", "elapsed_seconds", "error")}
    print(json.dumps(data, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    send = sub.add_parser("send", help="start a job and follow it to the end")
    send.add_argument("--repo", required=True, help="git repository to work on")
    send.add_argument("--title", required=True)
    send.add_argument("--prompt", required=True)
    send.add_argument("--out", required=True, help="folder for status.json and result.json")
    send.add_argument("--model", help="default: the server's default model")
    send.add_argument("--verify", help="command from the config's verify_allowlist")
    send.add_argument("--max-minutes", type=int, default=20)
    send.add_argument("--config", default="~/.config/agy-mcp/config.toml")
    send.add_argument("--state-dir", default="~/.local/state/agy-mcp-cli")
    send.add_argument("--agy", help="agy binary; default: PATH, then ~/.local/bin/agy")
    for name in ("check", "fetch"):
        show = sub.add_parser(name, help=f"{name} a job by its --out folder")
        show.add_argument("--out", required=True)
    args = parser.parse_args()
    return asyncio.run(_send(args)) if args.command == "send" else _show(args)


if __name__ == "__main__":
    sys.exit(main())
