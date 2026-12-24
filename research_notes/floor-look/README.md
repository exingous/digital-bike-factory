# What the floor looks like (E06-S10)

`sketch.html` is throwaway: open it in a browser. It plays Wednesday of training week 3 twice, once with "closest deadline
first" and once with the neural network, from a real run in the factory with 4 carts. Take the look from it, not the code.

`uv run python research_notes/floor-look/export.py` makes it again from `sketch.template.html`.

![The sketch at 17:20](sketch.png)

What it showed:
- Small drawn bikes stay readable in a square of 45 pixels, and on a phone down to about 30. Below that the machine names go.
- Two factories side by side need no explanation: on this day 47 machine hours are blocked on one side and 1 on the other.
- One day of both sides is about 230 kB as text. The website plays the simulator itself and needs none of it.

Not tried: the same floor seen at an angle, and real 3D.
