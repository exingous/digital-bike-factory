S=/private/tmp/claude-501/s/886233317136/scratchpad
cd /Users/leo/Documents/Uni/dev/Projet/digital-bike-factory/.claude/worktrees/agent-a0eabfe751c667f6d
uv sync --no-dev -q --reinstall-package bikefactory-core && .venv/bin/python $S/same100.py | diff - $S/same-main.txt && echo SAME
export PYTHONPATH=$S/carts
.venv/bin/python $S/carts/check.py || exit 1
.venv/bin/python $S/carts/measure.py small - 41001 200 expert all
