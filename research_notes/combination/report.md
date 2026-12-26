# A third player: genetic algorithm + neural network

Literature study, 26 December 2026. No code was changed and nothing was trained. The Stack Overflow page was not read: the site refuses automated reading.

How to read the claims: **[S]** is in the source, **[M]** was measured here on stored files or by playing a few weeks, **[I]** is my own inference.

Words used throughout:

- **GA**: the genetic algorithm. It evolves one weighted sum of the facts.
- **ES**: evolution strategies, the way our network learns. It tries small random changes in pairs (a change and its opposite) and moves toward what earned more.
- **Generation**: one round of learning, 360 simulated weeks. 150 generations are 54,000 weeks.
- **Seed**: the number that fixes the luck of one training. Other seed, other result.
- **Residual**: a small correction added to the score of a player that already works.

---

## 1. The answer in 5 sentences

1. The best combination is **"evolve, then learn"**: the GA evolves the weighted sum for about 20 generations, that sum is copied into the network so that it plays almost the same, and ES then improves the whole network for the other 130 generations.
2. It fits all the rules, needs no new Rust code, and costs the same 54,000 weeks.
3. I am fairly sure (about 75%) that it will be at least as good as the GA alone, because it starts from a GA player and the best generation is kept.
4. I am **not** sure that it beats both: I give a clear win about 15 to 20%, and a tie with the better of the two is the most likely result.
5. I found no study that tests exactly this (GA, then ES, on a small network, with equal practice), so the honest promise is "a fair experiment with a real chance", not "a stronger player".

The percentages are my judgement, not a calculation.

---

## 2. The options

"Extra training time" is per training, compared with today's 54,000 weeks (10 to 20 minutes).

| Option | How it would work here | Evidence | Expected gain | Risk | Work to build | Extra training time | Fits the rules? |
|---|---|---|---|---|---|---|---|
| **A. Evolve, then learn** (families 1 and 2) | GA for 20 generations, exact copy into the network, ES for 130 | For: a simulated robot task, 10 agents: start + ES refinement 1.135 s, against 1.565 s for continuing without ES; ES alone found nothing [EvolSAC]. Two stages +26.5% success over PPO, 9 seeds [TD-ES]. Against: ES first did not help PPO [Pretraining]; a hybrid was worse than one method at equal budget, 4.693 against 4.386 (lower is better), 5 seeds [Hybrid LoRA] | At least GA level; a clear win is possible, not likely | The early steps damage the good start | Small: a copy function and a two-stage command | None | Yes |
| **B. Sum + network, both learned by ES from nothing** (family 2) | The same network shape, but the sum starts at zero | Linear + 16 units against a network of 64 units, 5 seeds: +17.5% with ES, averaged over the whole learning [SCN]. Final scores are mixed | Small | Learns no better than today's network | Very small once A exists | None | Yes. **Needed as the control for A** |
| **C. No combination: better use of the same weeks** (family 5) | Network: 180 pairs × 1 week instead of 60 × 3 | "Always beneficial to prefer a larger population over an increased number of evaluations", at every noise level tried, one task [NeuroEvoBench] | Small, for the network itself | Changes a player that is already published | One setting | None | Yes, but then it is not a combination |
| GA directly on the network's numbers (family 3) | 60 candidate networks, mutation, no crossover | GA beat ES on several Atari games, but needed about 15 times longer on the humanoid, for slightly less [Deep GA]. GAs "generally outperformed by ES", 9 tasks, 5 runs [NeuroEvoBench] | Negative | High | Small | None | Yes |
| Crossover between networks (family 3) | Mix two networks number by number | Children often keep less than 40% of the parent's result [PDERL] | Negative | High | Small | None | Yes |
| NEAT, HyperNEAT, WANN (family 3) | Evolution also grows the shape of the network | NEAT: starting small needs 3,600 evaluations, starting from random shapes 23,033, on pole balancing [NEAT]. WANN with tuned weights ties with a fixed shape: 932 against 918, 332 against 347 [WANN] | None shown for final strength | Medium | Large: the Rust network has a fixed shape | None | Yes |
| ERL, CEM-RL, PDERL (family 4) | A population plus a learner that uses the reward of each step | CEM-RL beats both its parts on 3 of 5 tasks, 10 runs, 1 million steps [CEM-RL] | None here | High | Very large | Unknown | **No counterpart**: they need a reward per decision and a critic (a second network that predicts the reward). We only have the profit of a week |
| Guided ES (family 4) | ES searches mostly in directions given by a rough gradient | Works when such a gradient exists [Guided ES] | Unknown | High | Medium | None | Only with a trick nobody tested: the spread of the GA population as the direction |
| PBT, several ES populations (family 5) | Many networks learn side by side, the worst copy the best | Populations of 10 to 80; 10 or fewer is less stable [PBT] | Negative | High: 10 networks get 15 generations each | Medium | None, or 10 times | Yes |
| MAP-Elites, novelty (NSR-ES) (family 5) | Rewards being different, not only good | Helps when the obvious path is a trap; on the normal humanoid plain ES was better (p < 0.05, 10 runs) [NSR-ES]. Quality-diversity methods want a collection, not one best player [CMA-MEGA] | Zero or negative | Medium | Medium | None | Needs a hand-made description of behaviour |
| CMA-ES on the network (family 5) | An ES that also learns which directions belong together | OpenAI-ES better or equal on every task, networks of 1,206 numbers and up [Pagliuca] | Negative | Medium | Medium | None | Yes |
| CMA-ES on the 69 weights (family 5) | A stronger opponent than the GA | Finds good linear players on many tasks, 5 seeds [Wong] | Some, for the GA's side | Low | Medium | None | Yes, but it is still one weighted sum |
| Evolved formulas, "genetic programming" (family 6) | Evolution writes a formula instead of 69 weights | Job shop: formulas best with a large budget, networks close behind and already good with a small or moderate one, linear only competitive with an extremely small one [Branke, abstract] | Possible | Medium: slow, long formulas | Large: a formula reader in Rust | Papers use much more: 1,024 formulas × 500 generations [GPRT] | Yes |
| Evolved facts for the network (family 6) | Evolution invents new inputs | Choosing facts helps formula evolution [Zhang, abstract]. Nothing found for ES networks | Unknown | High: two searches share one budget | Large | None, or much more | Yes |
| GA designs the factory, network runs it (family 7) | The GA buys machines, the network plays | Learning body and brain together found worse bodies than with a fixed brain, 10 runs, P < 0.005 [Mertan] | Large on another question | High if both learn at once | Large | Several trainings | Yes, but **another game**: it can't be compared with the two players |

---

## 3. The best candidates in detail

### Why a start from the GA makes sense here

- **The GA is faster early, the network is better late.** [M] In the stored trainings for the points goal (5 seeds each), the GA leads until generation 30 to 40. Then the network passes it.

| Generation | GA (points) | Network (points) |
|---|---|---|
| 10 | 87.69 | 72.23 |
| 20 | 90.00 | 86.24 |
| 30 | 90.36 | 89.59 |
| 40 | 90.55 | 90.96 |
| 80 | 91.32 | 92.15 |
| 147 | 91.56 | 92.54 |

- **The time saved is small.** [M] Switching at generation 10 to 20 saves the network 11 to 13 generations of 150. At the end of a training, that many generations bring only 0.03 to 0.1 points, while two trainings differ by 0.24. So a head start alone will not be visible. A real gain must come from **ending in a better place**.
- **For profit, that is possible.** [M] The network starts at -$122,169 a week, is flat from about generation 90, and ended $489 ± 304 below the GA. Yet it can represent the GA's sum. So learning stopped short of something the network is able to do. [I]
- **Fewer numbers are easier to search.** [M, a toy calculation] With 60 pairs and moderate luck, the ES direction agrees with the true uphill direction by 0.55 for 69 numbers and 0.13 for 1,680 (1 is perfect).
- **The open question is known.** [S] The Deep GA authors ask whether GA-style search "is better early on in the search process, but switching to a gradient-based search later allows further progress". They did not test it.

There is no GA learning curve for the profit goal yet. The best moment to switch is therefore measured on the old goal only.

### Candidate A: evolve, then learn (recommended)

**Stage 1, 7,200 weeks.** The GA exactly as today, for 20 generations.

**The copy.** The sum goes into the network without changing what it means:

1. First layer: unit 1 gets the weights, unit 2 gets the same weights with the opposite sign. Together they carry the sum, because each unit cuts off everything below zero.
2. Second layer: units 1 and 2 pass those two values on, and read nothing else.
3. Last sum: +1 for unit 1, -1 for unit 2, and **0 for the other 14**.
4. The other units start with random numbers. They have no influence yet, but learning can switch them on.

**Stage 2, 46,800 weeks.** ES on **all** the numbers, for 130 generations. The copied sum is not frozen.

**Checked by playing** [M] (the published GA, copied into the published network's shape, 60 tuning weeks, no learning):

| Player | Profit a week | Against the GA | Identical weeks |
|---|---|---|---|
| GA | $26,416 | | |
| Copy, same scale | $26,439 | +23 ± 71 | 48 of 60 |
| Copy, scale ¼ | $26,615 | +199 ± 374 | 26 of 60 |
| Published network | $25,875 | -541 ± 449 | 0 of 60 |

In exact arithmetic the copy is perfect: 0 different choices in 20,000. In the simulator, smaller numbers and rounding flip a few near-ties. The differences in profit are ties. These are the weeks on which the GA's best generation was picked, so its level is a little flattering.

**How to add a correction of the same size.** This is the point that is easy to get wrong.

- The GA's weights are about 1.33 on average, the published network's numbers about 0.32. ES changes every number by about 0.05. On a copy at full scale that is a whisper; the correction would also have to shout to be heard.
- **Divide the evolved weights by 4 before the copy.** Choices only depend on which score is highest, or on whether it is above 0, so this does not change the player, apart from rounding.
- Measured with 40 pairs of 3 weeks [M]. "Real share" is how much of the difference within a pair is not luck. These shares are rough estimates.

| Start | Lost by a change of 0.05 | Real share |
|---|---|---|
| Copy, same scale | $54 | 0.11 |
| Copy, scale ¼ | $2,792 | 0.39 |
| Published network | $2,560 | 0.29 |

At scale ¼, the copy reacts to today's settings like the network they were chosen for. No fixed limit on the correction is needed, and such a limit would be a hand rule.

**Starting settings**

| Setting | Value | Where it comes from |
|---|---|---|
| GA: candidates, parents, stay, weeks | 60, 12, 4, 6 | Today's GA |
| Switch | After generation 20 (15 to 25 is equally defensible) | Our stored curves [M] |
| Which sum is copied | The best generation on the judging weeks | Today's rule for the GA |
| Scale | ¼ | Measured above [M] |
| Last sum of the 14 other units | 0 | Residual Policy Learning [S] |
| Pairs, weeks, change | 60, 3, 0.05 | Today's network |
| Step | 0.005, rising to 0.02 over 10 generations | [I] Adam takes full steps from the start, even when it only sees noise |
| Learned together, nothing frozen | Yes | Structured Control Nets [S] |
| Kept at the end | The best of all 150 generations, GA stage included | Today's rule |

**What must not get lost**

- **Orders and conversions.** They compare with 0, not with each other. The copy has no added constant, so 0 stays 0.
- **The zero start of the last sum.** With random numbers there, the good player is destroyed at once.
- **The early generations.** Residual Policy Learning also saw a drop early in training before it recovered [S]. A dip of a few generations is normal; one that lasts is a failure.

**Evidence for and against**

- For: a residual that started at zero needed about 10 times less practice on one of three pushing and grasping tasks. On the other two it ended level with learning from nothing [S].
- For: ES improved an already trained network where more of the first method did not (table above) [S]. There, however, ES also got to aim at the true score, which the first method could not.
- Against: with a first stage that lands in a bad place, the second stage could not leave it [S, Hybrid LoRA; a language model, a very different setting].
- Against: warm starts can generalise worse than fresh ones [S, abstract only; image recognition].

**Cheap checks that can reject it**

1. **Copy check, no learning, under a minute.** Done above: passed.
2. **One short run, about 5 minutes.** This *is* a training, so under D-032 it is Leo's to allow and start. Copy the published GA and run 50 generations of ES. Play the start and the end on 300 new tuning weeks. **Reject A if the end is not better than the start by more than the margin.** If ES can't improve a finished sum, it won't improve a half-finished one into a winner.
3. **Watch the first 10 generations.** If profit falls by more than about $3,000 and is not back by generation 20, try a smaller step once. Then stop.

A run that starts from the published GA is only a check. It had 54,000 weeks of practice before, so it can never be the third player.

### Candidate B: the same network, the sum from nothing (the control)

Identical to A, but stage 1 is skipped and the copied weights are 0. ES gets all 150 generations.

- **Why it matters:** if A wins, was it evolution, or just the direct path from facts to score? Only B can tell. Without B, "the combination helped" is not proven.
- **Evidence:** the linear + nonlinear network of Structured Control Nets had about the same size of nonlinear part as ours (16 units) [S]. Its +17.5% is an average over the learning, so it mostly shows **faster** learning. Best final scores with another learner went both ways: 3,310 against 3,386, and 2,222 against 1,078.
- **Limit:** ES changes units 1 and 2 separately, so they do not stay an exact sum. A true direct path would need a small Rust change.

### Candidate C: more pairs, fewer weeks (the honest alternative)

180 pairs × 1 week costs the same 360 weeks as 60 pairs × 3.

- NeuroEvoBench found the larger population better at every noise level tried, on one simulated robot [S].
- With our measured share of luck, I calculate that it is worth about 1.2 times the practice [I]. On a flat part of the curve that is little.
- **If it is adopted, both the network and stage 2 of A must get it.** Otherwise the third player wins through a better setting, not through the combination.

### Later: the GA buys machines, the network runs them

This is the strongest division of labour, but it is the machine market (E13), not a third player.

- Earlier measurements: moving a machine, even for free, brings +$86 ± 213, so nothing (D-048). Buying was not measured.
- Do it in two steps: design with a **fixed, cheap** player, then train the network on the finished design. In 3 of 4 settings, retraining on the designs found with a fixed controller beat designing and learning together [S, Mertan]. A new body needs a brain that knows it, so good new designs look bad at first and are thrown away.
- One study learns one player for many designs at once, and reports success [abstract only, Schaff]. It uses a gradient that we don't have.

---

## 4. What not to do, and why

- **Don't glue two finished players together.** A linear and a nonlinear player, trained apart and then added, reached 18% of the jointly trained one with ES [S, SCN].
- **Don't cross two networks.** The same behaviour can be stored in many orders of the units, so a mix of two good networks is usually a bad one [S, NEAT, PDERL].
- **Don't switch late.** After generation 40 the GA is behind the network, so every extra GA generation is lost practice [M].
- **Don't freeze the evolved sum, or cap the correction by hand.** The first wastes part of what can be learned, the second is a rule over the network (D-052).
- **Don't use ERL, CEM-RL or PDERL because the name fits.** Their strength is a learner that uses each step's reward. Ours sees one number a week.
- **Don't split the budget over many networks.** Ten networks would get 5,400 weeks each. At generation 15 today's network is far below the GA.
- **Don't let the network imitate.** Several good results come from imitation: PPO's best went from -42.47 to -13.37 after imitating evolved solutions [S, Maus]. Those solutions had seen the future of each run, and their practice was extra. Copying numbers is not imitation: the evolved sum *is* the player that goes on learning.
- **Don't count on the third player for the headline.** If it ties, say so. "Combining them did not help, and here is the proof" is also a good result for the page.

---

## 5. A fair comparison

**Practice**

- 54,000 weeks for everyone. The third player's 7,200 GA weeks count.
- The same 100 judging weeks after each generation, 150 times each.
- The same effort on settings. Every try for the third player (switch, scale, step) is an advantage the others did not get. Fix them now, or write down how many were tried.
- Weeks spent on checks are reported, not hidden.

**Players:** GA, network, A, and B as the control. All trained on the final factory and for profit.

**Seeds**

D-037 plans 5 trainings each. This is the chance that a real difference is found [M, simulated with the old spread of 0.24 points]:

| Real difference (points) | 5 seeds | 10 seeds | 20 seeds |
|---|---|---|---|
| 0.2 | 12% | 29% | 46% |
| 0.3 | 25% | 57% | 81% |
| 0.5 | 64% | 95% | 100% |
| 0.7 | 91% | 100% | 100% |

- The known gap between network and GA was 0.70 points. The third player must beat the *better* one, so its gap will probably be smaller. With 5 seeds, a real gain of 0.3 is missed 3 times out of 4.
- **I recommend 10 seeds each.** With 4 players that is 40 trainings, about 7 to 13 hours of computer time. The literature agrees: in one worked example, 5 seeds miss a real difference 51% of the time and 10 seeds 19% [S, Colas].
- The spread for the profit goal is unknown: there is one training each. The first 5 seeds will show whether 10 are enough. Decide the number **before** looking at who wins.

**Statistics**

- All play the same unseen test weeks, once.
- Average over the trainings, with a margin that contains both the luck of the weeks and the luck of the training, as in D-037. With 10 seeds, 2.78 becomes 2.26.
- "Beats both" means that **both** differences are larger than their margins. No further correction is needed when both must hold (from memory, not checked).
- Welch's t-test suits two groups with different spreads [S, Colas].
- Show every training as a dot, not only the average. A tie is a tie.
- To say that *evolution* helped, A must also beat B.

---

## 6. The five claims that matter most, checked again in the sources

| Claim | Result |
|---|---|
| Joint linear + small network learns faster with ES (+17.5%), and glued players reach 18% | **Holds.** But the 17.5% is an average over the training, not the final strength |
| A residual that starts at zero needs about 10 times less practice | **Corrected.** Only on one of three tasks shown together; on the two others it ends level |
| GA early and gradient-like search late is an open question; the GA took about 15 times longer on the humanoid | **Holds** |
| ES generally beats GAs on networks; more candidates beat more repeats | **Holds.** The second part was shown on one task |
| Linear rules are only competitive with an extremely small budget; networks are good with a small or moderate one | **Holds, but only the abstract could be read.** Its methods were CMA-ES and genetic programming |

One more correction: in Maus, PPO alone reached -42.47 at best and -141.98 at the end. An earlier note of mine had -46.2, which is the rule made by hand.

**What I doubt**

- The curves behind "switch at 20" are from the points goal and an earlier factory.
- The real shares come from 40 pairs each and could easily be off by 0.15.
- The published players know 60 facts and have 1,536 numbers. Today's code has 69 facts and 1,680 numbers, so the copy must be checked again.
- Most of the hybrid literature is about robots with a reward at every step. How much of it carries over to one noisy profit a week is my inference.

---

## 7. Sources

"In part" means that I read the method, the results or the tables that the claim needs, not every page. No paper was read in full from the first to the last page; Structured Control Nets came closest.

**Read in part (34)**

| Short name | Source | Used for |
|---|---|---|
| SCN | Srouji and others 2018, [arXiv 1802.08311](https://arxiv.org/abs/1802.08311) (nearly all) | Sum + network, learned together |
| RPL | Silver and others 2018, [1812.06298](https://arxiv.org/abs/1812.06298) | Zero start |
| Booster | Residual learning for a rocket booster, 2026, [2612.06528](https://arxiv.org/abs/2612.06528) | Residual 65.2% ± 3.2 against 57.9% for its base, 4 seeds |
| Deep GA | Such and others 2017, [1712.06567](https://arxiv.org/abs/1712.06567) | GA on networks, the open question |
| ES and gradient | Zhang, Clune, Stanley 2017, [1712.06564](https://arxiv.org/abs/1712.06564) | ES learns even with a rough direction |
| NeuroEvoBench | Lange and others 2023, [2311.02394](https://arxiv.org/abs/2311.02394) | GA against ES, pairs against repeats |
| Pagliuca | Pagliuca, Milano, Nolfi 2019, [1912.05239](https://arxiv.org/abs/1912.05239) | OpenAI-ES against CMA-ES |
| Müller | Müller, Glasmachers 2018, [1806.01224](https://arxiv.org/abs/1806.01224) | Noise and many numbers. A partial counterpoint: a modern ES with step adaptation is their advice |
| Wong | Wong and others 2024, [2402.06912](https://arxiv.org/abs/2402.06912) | Linear players |
| CMA tutorial | Hansen 2016, [1604.00772](https://arxiv.org/abs/1604.00772) | CMA-ES defaults |
| ARS | Mania and others 2018, [1803.07055](https://arxiv.org/abs/1803.07055) | Simple search on linear players |
| Net2Net | Chen and others 2015, [1511.05641](https://arxiv.org/abs/1511.05641) | Growing a network without changing what it does |
| EvolSAC | Calì and others 2025, [2507.10030](https://arxiv.org/abs/2507.10030) | Start + ES refinement |
| TD-ES | 2025, [2511.09923](https://arxiv.org/abs/2511.09923) | Start + ES refinement (result from its abstract, method read) |
| Warp | Hirschowitz and others 2026, [2606.31043](https://arxiv.org/abs/2606.31043) | The shape of the correction matters with ES, 5 seeds |
| Pretraining | ES before deep RL, 2026, [2604.00066](https://arxiv.org/abs/2604.00066) | Negative result |
| Hybrid LoRA | 2026, [2605.11153](https://arxiv.org/abs/2605.11153) | Negative result |
| Maus | Maus, Frank, Glasmachers 2026, [2603.26750](https://arxiv.org/abs/2603.26750) | Evolution before learning, by imitation |
| GEP-PG | Colas and others 2018, [1802.05054](https://arxiv.org/abs/1802.05054) | Explore first, then learn |
| Vezzi | Vezzi and others 2023, [2309.09682](https://arxiv.org/abs/2309.09682) | Linear first, then a network |
| EPO | Mustafaoglu 2025, [2504.12568](https://arxiv.org/abs/2504.12568) | Evolution + PPO: small gains within the spread |
| CEM-RL | Pourchot, Sigaud 2018, [1810.01222](https://arxiv.org/abs/1810.01222) | Hybrid with a critic |
| PDERL | Bodnar and others 2019, [1906.09807](https://arxiv.org/abs/1906.09807) | Harm done by crossover |
| Guided ES | Maheswaranathan and others 2019, [1806.10230](https://arxiv.org/abs/1806.10230) | Needs a rough gradient |
| NEAT | Stanley, Miikkulainen 2002, [PDF](https://nn.cs.utexas.edu/downloads/papers/stanley.ec02.pdf) | Start small, crossover |
| WANN | Gaier, Ha 2019, [1906.04358](https://arxiv.org/abs/1906.04358) | Shape instead of weights |
| NSR-ES | Conti and others 2017, [1712.06560](https://arxiv.org/abs/1712.06560) | Novelty |
| CMA-MEGA | Tjanaka and others 2022, [2202.03666](https://arxiv.org/abs/2202.03666) | Quality-diversity |
| PBT | Jaderberg and others 2017, [1711.09846](https://arxiv.org/abs/1711.09846) | Populations of learners |
| Fab dispatching | 2025, [2505.11135](https://arxiv.org/abs/2505.11135) | ES trains a small dispatching network; up to 4% less tardiness on industry data |
| GPRT | Chen and others 2025, [2504.07779](https://arxiv.org/abs/2504.07779) | Evolved formulas + a network. +18.77% over manual rules in training; a lead of only 0.47% over a learned rival is also reported, and the text is unclear about which variant |
| Mertan | Mertan, Cheney 2024, [2402.09231](https://arxiv.org/abs/2402.09231) | The trap of designing and learning together |
| Colas | Colas and others 2018, [1806.08295](https://arxiv.org/abs/1806.08295) | How many seeds |
| Agarwal | Agarwal and others 2021, [2108.13264](https://arxiv.org/abs/2108.13264) | Intervals instead of single numbers |

**Abstract only (6)**

- Branke, Hildebrandt, Scholz-Reiter 2015, [10.1162/EVCO_a_00131](https://doi.org/10.1162/EVCO_a_00131): three ways to write a dispatching rule. The closest study to our factory.
- Hildebrandt, Branke 2015, [10.1162/evco_a_00133](https://doi.org/10.1162/evco_a_00133): a cheap estimate instead of some simulations helps formula evolution.
- Zhang and others, [10.1109/tcyb.2020.3024849](https://doi.org/10.1109/tcyb.2020.3024849): choosing facts for evolved rules.
- Ash, Adams 2019, [1910.08475](https://arxiv.org/abs/1910.08475): warm starts can generalise worse.
- Schaff and others 2018, [1801.01432](https://arxiv.org/abs/1801.01432): design and control learned together.
- DEPS, 2022, [2006.01738](https://arxiv.org/abs/2006.01738): the same, for systems with known formulas.

**Only skimmed for single facts:** ERL [1805.07917](https://arxiv.org/abs/1805.07917), Safe Mutations [1712.06563](https://arxiv.org/abs/1712.06563), OpenAI-ES [1703.03864](https://arxiv.org/abs/1703.03864).

**Wanted, but not readable:** the 2025 survey on genetic programming against reinforcement learning for scheduling by Xu and others ([10.1007/s10462-024-11059-9](https://doi.org/10.1007/s10462-024-11059-9)). It is the first thing to read by hand if evolved formulas become interesting. No claim here rests on it.

**Not found, after searching:** a direct test of GA then ES on a small network; a study with a GA that chooses machines while a learned network does the dispatching.

**From the project:** `results/final-comparison.md`, `data/network-training.json`, `data/genetic-algorithm.json`, `trainings/final/`, and decisions D-032, D-037, D-048 and D-052. The scripts for the numbers marked [M] are in throwaway code that was not kept here.
