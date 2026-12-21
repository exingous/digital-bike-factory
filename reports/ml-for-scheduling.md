# ML and operations research for the bike-factory twin

Scope: 4 machines (Cut, Weld, Paint, Assemble), 3 workers (Ana, Ben, Chloé) with skills and speeds, about 8 orders per day, each with a deadline. A GA learns 3 dispatch weights. Library versions below are the lines I would pin; check them at install time because I did not verify exact releases.

Honest framing first. A day has about 8 orders and about 32 operations. At that size, a good simple rule (EDD, or ATC/slack-based) is often within a few percent of optimal, and CP-SAT can prove the optimum in seconds. Most fancy methods will tie the best simple rule on many days. The showcase value is the rigorous comparison, including the ties, not a headline win.

## 1. Technique by technique

### Dispatching rules (SPT, EDD, critical ratio, ATC, weighted sums)
- What: priority rules choose the next job when a machine or worker frees up. SPT cuts flow time, EDD cuts max lateness, critical ratio is (time to due) / (remaining work), and ATC (Vepsalainen and Morton 1987) weights processing time by an exponential of slack.
- Fit: perfect. They are the baselines the GA has to beat and they cost nothing.
- Payoff: high for credibility. Slack-based rules (ATC, least slack) are strong on tardiness. The 3-weight GA contains EDD and SPT as special cases (Q6).
- Risks: with all orders released at 08:00, "oldest first" is meaningless (Q5). Dual-resource constraints (worker and machine, Q2) need a separate worker-assignment rule, and that rule often matters more than the job rule (Mehra, Treleven on DRC scheduling).
- Library: none. Plain Python.

### GA for rule weights
- What: a real-valued GA searches a weight vector w for the score sum(w_i * feature_i), evaluated on fixed training days.
- Fit: fine. 3 weights is a tiny search space, so random search or Optuna would find nearly the same optimum.
- Payoff: medium. Expect it to match EDD or slack within noise on many days and win on tight days where urgency has to be traded against quick jobs.
- Risks: noisy fitness (average over fixed days, Q9), overfitting to training days, unnormalised features (Q7).
- Library: DEAP (1.4 line) or a 60-line custom GA. Custom is easier to seed and read. pymoo (0.6 line) is only needed for NSGA-II.

### Bayesian optimisation (Optuna) and CMA-ES as GA alternatives
- What: TPE or GP-based search over the weights. Optuna (3.x or 4.x line) has samplers, pruning, and a dashboard.
- Fit: very good for 3 to 6 parameters.
- Payoff: an honest ablation of "GA vs random search vs TPE vs CMA-ES". Likely result: all land within noise of each other. That is a real finding.
- Risks: Optuna's seeded sampler is deterministic only for sequential runs, so avoid parallel trials when you need exact reproducibility.
- Library: Optuna, `cma`.

### Genetic programming hyper-heuristics (evolved dispatch formulas)
- What: evolve expression trees over features (slack, remaining work, queue length, worker speed) that act as priority functions. Key literature: Branke, Nguyen, Pickardt, Zhang (2016) "Automated design of production scheduling heuristics: a review"; Nguyen, Mei, Zhang (2017) "Genetic programming for production scheduling: a survey".
- Fit: moderate. Trees would mostly rediscover ATC-like forms. Feature terminals have to be chosen carefully.
- Payoff: good story ("the machine rediscovered ATC") and an interpretable formula. Beating ATC or EDD on 8 orders is unlikely, but matching it with a readable formula is a good result.
- Risks: bloat, overfitting, and weak variance control. Use parsimony pressure and held-out days.
- Library: DEAP gp module, or a small custom tree implementation.

### Multi-objective (NSGA-II)
- What: Pareto front of on-time rate against utilisation, mean tardiness, or worker overtime.
- Fit: good, and it looks good in a UI as a Pareto plot where you click a point to get a policy.
- Payoff: high for presentation, medium for science. Objectives conflict mildly at this scale, so the front may be short.
- Risks: noisy objectives distort dominance, so use the same fixed days for every individual.
- Library: pymoo (NSGA-II built in) or DEAP `selNSGA2`.

### Reinforcement learning dispatcher
- What: an agent picks the next (operation, worker) at each decision point. L2D (Zhang et al., NeurIPS 2020) uses a GNN over the disjunctive graph with PPO. For us a flat MLP policy and a Gymnasium env are enough.
- Fit: poor to moderate. The state is tiny and the horizon is about 32 decisions. L2D-style GNNs are designed for 10x10 to 100x20 instances and are overkill here.
- Payoff: low for results, high for showcase breadth if done carefully. Expect "RL roughly ties the GA and EDD, with higher variance".
- Risks: reward design (dense reward on tardiness increments vs sparse end-of-day score), huge seed variance, invalid actions (use action masking), and reproducibility. Report mean and spread over 5 or more training seeds, never the best seed.
- Library: Gymnasium (1.x), Stable-Baselines3 (2.x), `sb3-contrib` MaskablePPO, PyTorch. CPU is enough.

### Exact baseline (OR-Tools CP-SAT)
- What: interval variables per operation, `AddNoOverlap` per machine, an alternative-interval formulation for worker choice, and objective = weighted tardiness or number of late orders. It gives the optimal or best-bound schedule for each day.
- Fit: excellent. Classic job-shop benchmarks of 10 jobs x 10 machines are solved to optimality in seconds to minutes. Our 8 orders x 4 operations plus worker alternatives should solve in under a second to a few seconds.
- Payoff: the highest of any technique here. It gives the optimality gap for every policy ("EDD is 12% from optimal, GA 6%") and a ceiling that makes every other number meaningful.
- Risks: the offline optimum has perfect foresight (it sees all arrivals), so it is an upper bound and not an achievable online policy. Say this explicitly. Time-limited solves return the best bound plus a gap; log both. Fixed `random_seed` and `num_workers=1` for determinism.
- Library: `ortools` (9.x line).

### Surrogate model (gradient boosting predicting KPIs from the order mix)
- What: features of a day (counts by model, deadline tightness, total work, load per machine) predict on-time rate or tardiness under a given policy.
- Fit: good if you can generate thousands of days cheaply, which the sim can.
- Payoff: medium. A sub-millisecond answer to "can we accept this rush order?" is a nice product feature. Honest metric: R^2 and MAE on held-out days, against a trivial baseline (predict the mean, or linear on total work).
- Risks: a surrogate trained on the day distribution is wrong outside it. Show a calibration plot and the out-of-distribution failure.
- Library: scikit-learn (1.5+ line), LightGBM (4.x), SHAP (0.4x line) for attributions.

### Demand forecasting
- What: forecast daily order counts and mix from synthetic history.
- Fit: weak, since the data would be synthetic and from a known generator. Do it only as a pipeline demonstration, and label the data as synthetic.
- Payoff: low. Risk: it looks like theatre.

### Predictive maintenance
- What: simulate sensor streams (vibration, temperature, current, tool wear) that degrade before a failure, and train an anomaly detector or a remaining-useful-life regressor. Feed predicted failures into the what-if scenarios.
- Public data: AI4I 2020 (UCI id 601, 10,000 synthetic rows, CC BY 4.0, 5 failure modes, strongly imbalanced) for classification, and NASA C-MAPSS turbofan for RUL. Use them to validate the model code, then use your own synthetic generator for the factory.
- Credible synthetic data: a degradation process (a Wiener process with drift or a gamma process) towards a threshold, plus load-dependent wear, sensor noise, and censoring, with the generator parameters stored in data. Failures should be drawn from the hidden state, not from the sensor values, so the model has something to learn.
- Fit: moderate. Its link to scheduling (predict a breakdown, then preventive maintenance in a slot) is a nice closed loop.
- Risks: leakage (random train/test split over rows of the same machine run, so split by run), and imbalance (report precision/recall and PR-AUC, not accuracy).
- Library: scikit-learn (IsolationForest), LightGBM, `scikit-survival` optionally.

### Explainability and sensitivity
- What: for a dispatch decision, show each candidate order's feature contributions (w_i * feature_i) and the margin to the runner-up. For the weights, do a one-at-a-time sweep and a Sobol or Morris analysis of weights vs KPI.
- Fit: excellent, because a linear score is exactly decomposable. No SHAP needed for the policy itself.
- Payoff: high for the UI ("why did the machine pick order 5?"). A fitness landscape heatmap over pairs of weights shows how flat the optimum is, which is also an honest argument for why the GA and random search tie.
- Library: SALib (1.5 line) for Sobol, plain numpy otherwise. SHAP only for the surrogate.

### Simulation engine choice
- SimPy (4.x) is clean for processes and resources, but a custom event loop (a heap of events) is faster, easier to seed, and easy to make deterministic. For 5000 evaluations x 10 days per run, a custom loop or a numba-compiled one wins. Recommendation: custom event loop, keeping the engine free of the dispatch logic.

### Experiment tracking
- Plain TSV (as planned in results/runs.tsv) plus a config hash and git SHA per row is enough and better for a showcase. MLflow (2.x or 3.x line) is optional later, mainly as a UI.

## 2. Recommended ML roadmap order

1. Baselines with ATC and critical ratio plus the day generator with held-out days. Reason: everything else is measured against these.
2. CP-SAT optimal baseline early, right after the baselines. Reason: it turns every later number into a gap, and it validates the simulator (the CP-SAT schedule replayed in the sim must give the same score).
3. GA on 3 weights, then random search and Optuna as ablations. Reason: the core of the project, and the ablations answer the honest question of whether a GA is needed.
4. Explainability and weight sensitivity. Cheap, high UI value, and it needs only the linear policy.
5. NSGA-II multi-objective. Small step from the GA.
6. Surrogate model, then rush-order accept/reject. Uses the many cheap simulations that already exist.
7. Predictive maintenance, linked to the breakdown scenario.
8. GP evolved rules.
9. RL last. Reason: highest cost, highest variance, lowest expected payoff at this size. It also benefits from everything above, since the env, held-out days and CP-SAT gap are all reused.
10. Forecasting only if there is spare time and it is labelled synthetic.

## 3. Evaluation protocol recommendations

- Three disjoint day sets from distinct seed ranges: train (for fitness), validation (for picking hyper-parameters and early stopping), and test (touched once per final report). Same days for every policy.
- Paired comparison: per-day score difference against a baseline. Report mean difference with a bootstrap 95% CI (10,000 resamples, seeded) and a Wilcoxon signed-rank test. Use at least 200 test days. With 8 orders per day the per-day noise is large, so pairing matters.
- Report win/tie/loss counts per day, and the ties explicitly. A policy that ties EDD on 70% of days is a result.
- Multiple seeds: repeat GA, Optuna and RL runs with at least 5 seeds. Report the median and spread of the final test score, not the best run.
- Correct for multiple comparisons when comparing more than a few policies (Holm).
- Optimality gap per day: (policy score - CP-SAT score) relative to the optimum, with the solver status (OPTIMAL or best bound) noted.
- Stratify by load: light, normal and tight days, because a policy's advantage only appears on tight days (Q8).
- Robustness: evaluate on a shifted distribution (a different mix, a breakdown scenario) that the training did not include.
- Reproducibility: one seed derived per day via `numpy.random.SeedSequence.spawn`, no global RNG, `PYTHONHASHSEED` fixed, torch `use_deterministic_algorithms(True)` and a fixed seed for RL, a golden-run test that pins a scenario's results, and the config hash stored with each row.
- Leakage guards: tests asserting train and test seeds are disjoint, and that the normaliser is computed on train days only.

## 4. Feature ideas

- [core] E05: Disjoint train, validation and test day sets with a leakage test. 
- [core] E04: ATC and critical-ratio policies, plus a dual-resource worker-assignment rule that can be swapped.
- [core] E07: Paired bootstrap CIs, Wilcoxon, win/tie/loss table, and an automatically generated results page.
- [core] E12: CP-SAT optimal schedule per day and an optimality-gap column for every policy.
- [core] E12: Replay the CP-SAT schedule in the simulator as a cross-check of the engine (differential test).
- [core] E06: GA vs random search vs Optuna TPE vs CMA-ES ablation at equal evaluation budgets.
- [core] E14: Per-decision explanation: feature contributions per candidate order and margin to the runner-up.
- [core] E14: Weight-landscape heatmap and Sobol sensitivity on the 3 weights.
- [core] E14: NSGA-II Pareto front (on-time rate vs utilisation) with a selectable policy in the UI.
- [stretch] E14: GP-evolved dispatch formulas with parsimony pressure, shown next to ATC.
- [core] E15: LightGBM surrogate predicting day KPIs, with an honest baseline and a calibration plot.
- [stretch] E15: Rush-order accept/reject advisor that uses the surrogate and confirms with a real simulation.
- [stretch] E15: Order-demand forecast on synthetic history, labelled as synthetic.
- [core] E16: Degradation-process sensor generator with censoring and per-machine parameters in data.
- [core] E16: Anomaly detector and RUL model validated first on AI4I 2020 and C-MAPSS, split by run.
- [stretch] E16: Predicted-failure-driven preventive maintenance slot in the scheduler.
- [stretch] E13: Gymnasium env with action masking, MaskablePPO, 5+ seeds, compared on the same test days.
- [stretch] E13: Reward-design ablation (dense tardiness increments vs terminal score).
- [core] E03: Property-based tests (Hypothesis) of simulator invariants, plus golden runs.
- [core] E05: Seeds spawned via SeedSequence, with config hash and git SHA recorded in runs.tsv.
- [stretch] E19: Numba or vectorised evaluation, with a CI performance budget for evaluations per second.
- [stretch] E21: Model cards for the GA policy, surrogate and maintenance model, stating limits and the synthetic origin of data.
- [stretch] E17: Rolling-horizon rescheduling that uses CP-SAT with a time limit versus the learned policy, compared on disturbances.

## 5. Where a fancy method will probably not win

- GA, Optuna and CMA-ES on 3 weights: expect ties within noise. The GA's main contribution is a learned trade-off on tight days.
- RL: expect a tie or a loss against EDD and the GA, with much higher variance. Present it as a study, not a winner.
- GP: matches ATC at best.
- Surrogate: good on average KPIs but weak on individual days, because a day with 8 orders is dominated by a few critical orders.
- CP-SAT will win, because it has full foresight. That is its purpose: it measures the remaining headroom, which is probably small for a good rule.
- If the day generator makes days too easy (all on time) or too hard (all late), every policy ties. Tune it first (Q8).

## 6. Sources

- Zhang et al., Learning to Dispatch for Job Shop Scheduling via Deep Reinforcement Learning: https://arxiv.org/abs/2010.12367
- OR-Tools job shop guide: https://developers.google.com/optimization/scheduling/job_shop
- AI4I 2020 dataset (UCI 601): https://archive.ics.uci.edu/dataset/601
- NASA C-MAPSS (NASA prognostics data repository): https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/
- Branke, Nguyen, Pickardt, Zhang, Automated design of production scheduling heuristics: a review (IEEE TEVC, 2016)
- Nguyen, Mei, Zhang, Genetic programming for production scheduling: a survey (2017)
- Vepsalainen and Morton, Priority rules for job shops with weighted tardiness costs (Management Science, 1987)
- Deb et al., NSGA-II (IEEE TEVC, 2002)
- Gymnasium: https://gymnasium.farama.org
- Stable-Baselines3 and sb3-contrib: https://stable-baselines3.readthedocs.io
- DEAP: https://deap.readthedocs.io, pymoo: https://pymoo.org, Optuna: https://optuna.org
- SALib: https://salib.readthedocs.io, SHAP: https://shap.readthedocs.io, LightGBM: https://lightgbm.readthedocs.io
- Henderson et al., Deep Reinforcement Learning that Matters (AAAI 2018), on seed variance
- Demsar, Statistical comparisons of classifiers over multiple data sets (JMLR 2006), on Wilcoxon
