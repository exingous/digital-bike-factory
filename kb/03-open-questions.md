# Open questions

Each needs Leo's choice before the story named. Once decided, delete it here; its entry in kb/04-decisions.md records it (`Resolves: Q#`). Numbers are never reused.

2. **Who gets the job (E02-S02).** Does a free worker pick a job, a free machine pick a job, or does the AI pick both together?
3. **What one choice is about (E02-S02).** A job is one step of one order. Can the AI also choose to wait?
5. **When orders arrive (E03-S01).** The prototype spreads 200 orders over the first 14 hours, with 15 waiting at opening.
6. **If the network only ties with the genetic algorithm, as in the prototype (E05-S08).** What is then the headline?
7. **Scale of the facts the AI sees (E04-S01).** Minutes, counts and yes/no must be comparable.
8. **How tight the days are (E03-S01).** Loose days make every good method look the same; tight days must not look picked to win.
9. **Noise while training (E04-S01).** Do candidates share the same days, and do the days change each generation?
10. **Score of a day (E03-S02).** The reward for on time, the cost of late, the weight of rush orders.
11. **What a breakdown does to the job in progress (E02-S03).** Finished, paused or lost?
12. **When the AI learns of a what-if (E07-S01).** At the moment it happens, or from the morning?
13. **Train again for a what-if, or keep the same AI (E07-S01)?**
14. **How time moves (E02-S01).** From event to event (as in the prototype) or minute by minute.
17. **Language of the simulator (E02-S01).** Both "Revisit if" conditions of D-005 are met: the simulator takes nearly all the training time, and the website should run it without a server. Rust for both, or Python plus a browser copy?
18. **Bikes per order (E02-S03).** D-010's "Revisit if" (the factory grows) is met. The prototype uses one bike per order.
19. **Who teaches the network (E05-S09).** The expert rule (practice visibly improves it, 88% to 95% on time) or the genetic algorithm (a slightly better end result, but almost nothing left to see)?
