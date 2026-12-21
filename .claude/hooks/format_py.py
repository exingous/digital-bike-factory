#!/usr/bin/env python3
"""PostToolUse hook: ruff-format the .py file Claude just edited. Silent; never blocks."""
import json
import os
import shutil
import subprocess
import sys

try:
    data = json.load(sys.stdin)
    path = data.get("tool_input", {}).get("file_path", "")
except Exception:
    sys.exit(0)

if not path.endswith(".py") or not os.path.exists(path):
    sys.exit(0)

root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
pyproject = os.path.join(root, "pyproject.toml")
if shutil.which("uv") and os.path.exists(pyproject) and "ruff" in open(pyproject).read():
    cmd = ["uv", "run", "--quiet", "ruff", "format", "--quiet", path]
elif shutil.which("ruff"):
    cmd = ["ruff", "format", "--quiet", path]
else:
    sys.exit(0)  # no formatter chosen yet

subprocess.run(cmd, cwd=root, capture_output=True, timeout=60)
sys.exit(0)
