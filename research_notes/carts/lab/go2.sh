S=/private/tmp/claude-501/s/886233317136/scratchpad
cd /Users/leo/Documents/Uni/dev/Projet/digital-bike-factory/.claude/worktrees/agent-a0eabfe751c667f6d
export PYTHONPATH=$S/carts; P=.venv/bin/python; M=$S/carts/measure.py
$P $S/same100.py | diff - $S/same-main.txt && echo SAME
E="elsewhere, half kept;elsewhere, 3/4 kept;beside, then elsewhere, half kept;beside, then elsewhere, 3/4 kept"
$P $M small - 41001 200 expert "beside;gets;$E"
$P $M small - 41001 120 network "closest deadline;blocks, then idle;soonest in the way;luck 1;put;gets;$E"
$P $M small 1 41001 120 expert "closest deadline;blocks, then idle;beside;gets;$E"
$P $M small 1 41001 80 network "closest deadline;blocks, then idle;beside;gets;$E"
