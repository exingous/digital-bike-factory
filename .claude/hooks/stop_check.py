#!/usr/bin/env python3
"""Stop hook: (1) tests must pass when code changed, (2) remind once per session to update kb/.

Silent (zero tokens) unless it blocks. Never blocks twice in a row (stop_hook_active).
"""
import json
import os
import signal
import subprocess
import sys
import time

SECONDS = 270  # settings.json stops this hook at 300
IGNORED = ("reports/", "research_notes/", ".claude/state/", "CLAUDE.local.md")


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    if data.get("stop_hook_active"):
        return 0

    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    st = subprocess.run(
        ["git", "-C", root, "status", "--porcelain", "--untracked-files=all"],
        capture_output=True, text=True,
    )
    if st.returncode != 0:
        return 0

    paths = []
    for line in st.stdout.splitlines():
        p = line[3:].split(" -> ")[-1].strip('"')
        if p.startswith(IGNORED) or p.endswith(".DS_Store"):
            continue
        paths.append(p)

    kb_changed = any(p.startswith("kb/") for p in paths)
    work = [p for p in paths if not p.startswith("kb/") and p != "CLAUDE.md"]

    # 1. Tests, only once tests/ exists and code or deps changed.
    code_changed = any(
        p.endswith((".py", ".rs"))
        or p in ("pyproject.toml", "uv.lock")
        or (p.startswith("rust/") and p.endswith((".toml", ".lock")))
        for p in work
    )
    if code_changed and os.path.isdir(os.path.join(root, "tests")):
        # A session of its own, so that a stop at the time limit also reaches what make started.
        run = subprocess.Popen(
            ["make", "--silent", "test"], cwd=root, start_new_session=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:
            said, _ = run.communicate(timeout=SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(run.pid, signal.SIGKILL)
            return block(f"`make test` was stopped after {SECONDS} seconds, so nothing is checked. "
                         "Run it yourself and tell Leo the result.")
        if run.returncode != 0:
            tail = "\n".join(said.strip().splitlines()[-25:])
            return block(
                "Tests fail (make test). Fix them before stopping, "
                "or tell Leo why they are expected to fail.\n" + tail
            )

    # 2. kb reminder, at most once per session.
    if work and not kb_changed:
        state = os.path.join(root, ".claude", "state")
        os.makedirs(state, exist_ok=True)
        for f in os.listdir(state):  # drop markers older than 7 days
            fp = os.path.join(state, f)
            if time.time() - os.path.getmtime(fp) > 7 * 86400:
                os.remove(fp)
        marker = os.path.join(state, "kb-reminded-" + str(data.get("session_id", "unknown")))
        if os.path.exists(marker):
            return 0
        open(marker, "w").close()
        shown = ", ".join(work[:5]) + (" …" if len(work) > 5 else "")
        return block(
            f"Files changed outside kb/ ({shown}) and kb/ is untouched since the last commit. "
            "If Leo made a decision or a change landed, update kb/04-decisions.md and/or "
            "kb/05-progress.md now (CLAUDE.md, 'Keep the kb current'). "
            "If nothing is worth recording yet, reply only 'kb: nothing to record'."
        )
    return 0


def block(reason: str) -> int:
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
