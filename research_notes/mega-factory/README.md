# A mega factory next to the small one (26 December 2026)

Leo: 4 to 5 times the small factory, with machines like those of really large factories, some of which work on several bikes at once.

## What real ones do
| | Number | From |
|---|---|---|
| Bikes a day | target of 1,000 e-bikes, one shift, 500 employees, 3 assembly lines of 27 stations | [Gazelle, Bike Europe 2026](https://onlinemagazine.bike-eu.com/en/edition-september-2026/dutch-heritage-meets-high-tech-at-gazelle) |
| Assembly line | at most 85 seconds at each station, a bike every 30 seconds from the 3 lines | the same |
| Paint line | about 80 frames an hour hanging on a chain, 5 people | [PCI Magazine 2015](https://pcimag.com/articles/100958) |
| Colour change on a line | about 15 minutes, up to 10 a day, frames sorted by colour first | [Cycle Union, Wagner 2019](https://www.wagner-group.com/uk/industry/references/cycle-union/) |
| Wheels | up to 650 in 8 hours: 2 lacing machines and 2 truing robots | [Holland Mechanics](https://hollandmechanics.com/en/?p=6959) |
| Welding robots | 3 minutes a frame, 5 for an e-bike, against 35 to 45 by hand | a seller and a forum, only seen in search results |
| Laser cutting of tubes | parts for 1,600 frames a day | Raleigh in the 1990s, only seen in search results |

## The machines: 1,250 bikes a day, 5 times the small factory
Leo wants no lines: large machines, each for its own thing, and some that do two (D-063). That is 78 bikes an hour in two shifts. The numbers of bikes at once and of people are invented,
from the speeds above.

| Machine | Steps | Bikes at once | Minutes | People | An hour | How many |
|---|---|---|---|---|---|---|
| Tube machine: laser and bender in one | Cut and Bend | 4 | 6 | 1 | 40 | 3 |
| Welding robot cell with a turning table | Weld | 2 | 6 | 1 | 20 | 5 |
| Sanding robot | Sand | 2 | 4 | 1 | 30 | 3 |
| Paint tunnel, all of one colour, 15 minutes to change | Paint | 12 | 9 | 2 | 80 | 2 |
| Decals table, by hand | Decals | 1 | 5 | 1 | 12 | 4 |
| Wheel machine: laces and trues | Wheels | 2 | 3 | 1 | 40 | 3 |
| Assembly station with lifts | Drivetrain and Assemble | 4 | 20 | 4 | 12 | 8 |
| Test stand | Test | 4 | 6 | 1 | 40 | 3 |

31 machines, about as many as in the small factory, for 5 times the bikes. Machines that cut and bend tubes in one go exist ([BLM Group](https://blmgroup.com/all-in-one), read as a search result).
One spare of the most important ones is for breakdowns. Whether 1,250 a day really fit was then checked by playing.

## What playing changed
E19-S02, 27 December 2026. The expert rule played the same 5 tuning runs in each line (numbers 8001 to 8005): bikes finished a day in
weeks 2 and 3, when 1,250 and when 1,500 are ordered a day. With 1,250, at least 99.8% were on time in every line, also where the pile grew: an order is due
after 10 to 15 working days. So look at the bikes a day.

| Factory | 1,250 ordered | 1,500 ordered |
|---|---|---|
| The table above, with room for 2 jobs a machine before each step, and 56 workers a shift | 987 | 996 |
| **data/mega-factory.json** | **1,235** | **1,309** |
| but with room for 2 jobs a machine before Paint, Decals and Wheels, not 6 | 998 | 1,003 |
| but only 8 assembly stations, with 56 workers a shift, not 60 | 1,185 | 1,237 |
| but only 8 carts | 1,163 | 1,223 |
| but 16 carts | 1,233 | 1,316 |

- **More room around the tunnels**: the bikes of 6 jobs a machine can wait before Paint, Decals and Wheels, not of 2. Before Paint, frames can then be sorted by
  colour. After it, 12 frames come out at once and need places. This is what the first plan lacked.
- **A ninth assembly station**, so 32 machines.
- The speeds of the machines are those of the table.
- **Needing several people at once costs little**: if every tunnel and station needed only 1 person, it would build 1,238 and 1,337.
