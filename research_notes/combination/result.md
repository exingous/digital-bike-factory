# The check of 26 December 2026: does the network improve what the genetic algorithm found?

Rule fixed before the run: the best generation must earn more than the start on fresh weeks, by more than the margin of error. It does not (+170 ± 299): rejected (D-057).
The run also played weeks 9001 to 9300, which had been used before, so the verdict is on 12001 to 12300.

```
generation, profit on the judging weeks
0 26287 0.917 refused 146 colours 289 3s
1 26208 0.912 refused 142 colours 288 10s
2 26418 0.911 refused 141 colours 286 16s
3 26515 0.910 refused 139 colours 286 23s
4 26319 0.909 refused 140 colours 290 29s
5 26062 0.907 refused 142 colours 290 36s
6 26179 0.911 refused 143 colours 291 42s
7 26276 0.912 refused 143 colours 290 49s
8 26378 0.910 refused 141 colours 287 55s
9 26168 0.901 refused 139 colours 283 62s
10 26159 0.894 refused 137 colours 279 68s
11 26114 0.888 refused 137 colours 277 75s
12 26071 0.887 refused 139 colours 274 82s
13 26052 0.894 refused 143 colours 273 88s
14 26132 0.903 refused 147 colours 275 95s
15 26107 0.906 refused 149 colours 276 101s
16 26220 0.909 refused 150 colours 278 109s
17 26039 0.906 refused 150 colours 277 121s
18 25902 0.900 refused 149 colours 275 130s
19 26198 0.897 refused 146 colours 273 139s
20 26153 0.891 refused 142 colours 272 150s
21 26083 0.890 refused 142 colours 273 161s
22 26114 0.895 refused 144 colours 273 172s
23 26078 0.899 refused 146 colours 275 182s
24 26172 0.903 refused 147 colours 275 191s
25 26117 0.908 refused 150 colours 279 200s
26 25877 0.910 refused 153 colours 280 211s
27 25864 0.914 refused 154 colours 283 221s
28 25971 0.916 refused 153 colours 282 229s
29 25928 0.914 refused 154 colours 283 238s
30 25741 0.913 refused 154 colours 285 247s
31 25849 0.910 refused 153 colours 286 255s
32 25711 0.905 refused 152 colours 284 261s
33 25617 0.901 refused 150 colours 283 268s
34 25613 0.895 refused 149 colours 280 274s
35 25885 0.898 refused 147 colours 281 281s
36 25450 0.892 refused 149 colours 275 287s
37 25701 0.891 refused 148 colours 277 294s
38 25555 0.894 refused 150 colours 274 300s
39 25933 0.900 refused 150 colours 275 306s
40 26046 0.904 refused 151 colours 273 313s
41 26102 0.908 refused 154 colours 273 319s
42 26005 0.910 refused 156 colours 272 326s
43 26202 0.915 refused 155 colours 274 332s
44 26138 0.912 refused 155 colours 273 338s
45 26088 0.908 refused 153 colours 272 345s
46 26507 0.906 refused 148 colours 269 351s
47 26410 0.903 refused 145 colours 269 358s
48 26534 0.900 refused 143 colours 269 364s
49 26407 0.897 refused 141 colours 270 371s
50 26318 0.895 refused 140 colours 270 377s
best generation 48 {'start': 27838, 'best': 27925, 'last': 27894, 'genetic': 27786, 'network': 27540}
best - start: +88 ± 380
best - last: +32 ± 370
best - genetic: +140 ± 386
best - network: +386 ± 383
start - genetic: +52 ± 148

tuning weeks 12001 to 12300
start       27803  on time 0.926  refused 138  colours 291
best        27973  on time 0.912  refused 136  colours 271
last        28137  on time 0.909  refused 132  colours 271
genetic     27784  on time 0.927  refused 138  colours 291
network     27373  on time 0.934  refused 149  colours 280
expert      22050  on time 0.932  refused 165  colours 377
best - start: +170 ± 299
last - start: +334 ± 210
best - genetic: +189 ± 241
best - network: +600 ± 308
start - genetic: +19 ± 217
network - genetic: -411 ± 254
```
