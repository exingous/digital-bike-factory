S=/private/tmp/claude-501/s/886233317136/scratchpad
cd /Users/leo/Documents/Uni/dev/Projet/digital-bike-factory/.claude/worktrees/agent-a0eabfe751c667f6d
export PYTHONPATH=$S/carts; P=.venv/bin/python
$P $S/carts/retune.py small 150 300
$P $S/carts/days.py small - 44001 60 expert beside "nearest;beside + place to colour on a machine;beside, then elsewhere, 3/4 kept"
$P $S/carts/days.py small - 44001 30 network beside "nearest;beside + place to colour on a machine;beside, then elsewhere, 3/4 kept"
$P $S/carts/days.py mega - 44001 16 expert nearest "beside"
$P $S/carts/retune.py mega 24 40
