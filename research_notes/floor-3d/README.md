# The factory in 3D (E16-S01)

Open `sketch.html` with a double click: nothing to install, and nothing comes from the internet. It is throwaway, but
E16-S02 can take the shapes and the light from `src/`.

It plays Wednesday of the made-up week 2601. The simulator plays the week live in the page (a week takes about 0.1 s), and
`day.ts`, `moves.ts` and `carts.ts` of the website say where everything is at each minute. Only the drawing is new.

![Wednesday, 15:45](day.jpg)

Try: drag to turn, scroll to zoom, right drag to move, the mouse on a machine for what it does. Choose "closest deadline first"
to see a jam. Move the time to 20:00 to see the evening. Keys: arrows, `+`, `-`, `0` for the first view, space for play.

| A jam | The evening | Close |
|---|---|---|
| ![](jam.jpg) | ![](evening.jpg) | ![](close.jpg) |

## The three directions
1. **Daylight** (chosen): off-white, dark green and birch wood. Friendly, and the machines have a face.
2. **Evening** (`?look=evening`): dark, and only machines at work have a lamp. One sees at once who works, but a whole page
   in the dark is heavy, and it hides the machines that stand still.
3. **Blueprint** (`?look=blueprint`): all in one blue, like today's page. Bikes and orange stand out most, but it looks like plastic.

![](direction-evening.jpg) ![](direction-blueprint.jpg)

The winner is 1 that becomes 2: from 17:00 it gets dark, and the lamps of the machines at work go on.

## How to read it
- A bike starts as loose tubes, is one piece after Weld, has a colour from Paint, wheels after Wheels, then a chain, then a saddle
  and handlebars. A yellow flag is a rush order, an exclamation mark a late one. Finished bikes stand outside: the row is the number.
- Orange is only for trouble with room: a blocked machine also has a sign with the minutes, a full area also a thick edge.
- Broken: a fence around it, darker, and a sign. Changing colour: the new one rises on the back wall, and a sign says both.
- The line on the floor in front of a machine is how far the job is. Free workers and the mechanic stand at the benches.

## Speed and size
Measured on this Mac (M3) at 2880 x 1800 pixels in Chrome 1440 x 900, on the graphics chip and not in software:

| | with the screen's limit of 60 | without a limit |
|---|---|---|
| 15:45, 87 finished bikes outside | 60 frames a second | 126, 1 in 100 frames takes 16 ms or more |
| 23:30, 186 bikes outside | 60 | 117 |

The Mac was locked, so Chrome ran without a window. `sketch.html?fps` shows the number in your own window. No other computer was tried.

Size: 1.1 MB, 332 kB zipped, all in one file. Today's page is 202 kB zipped.

## Still weak
- From behind, the tool walls and the gears hide the bikes. The first view is made for the front.
- A cart or a sign can cover a name on the floor. "5 Paint" is hidden most often.
- Workers and the mechanic don't walk: they disappear and appear, as in the simulator.
- Before Wheels, a small frame on its foot is harder to recognise as a bike.
- In the first view the exclamation marks are very small. With "closest deadline first" nearly every bike has one.
- At 64x bikes seem to jump. A cart that sets off beside another one touches it for a moment.
- On a phone it works and can be read, but was only tried in a small window, not on a real phone.

## Make it again
`make rust-browser` once, then here `npm ci` and `npm run build`. For the address: `?run=expert&at=17:30&speed=1&still&fps`.
