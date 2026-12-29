S=/private/tmp/claude-501/s/886233317136/scratchpad
cd /Users/leo/Documents/Uni/dev/Projet/digital-bike-factory/.claude/worktrees/agent-a0eabfe751c667f6d
export PYTHONPATH=$S/carts; P=.venv/bin/python; M=$S/carts/measure.py
$P $S/same100.py | diff - $S/same-main.txt && echo SAME
$P $M small - 41001 200 expert "beside;steps"
$P $M mega - 41001 40 expert "beside;steps"
$P $M small - 41001 120 network "beside;steps"
$P $M mega - 41001 40 network "beside;steps"
