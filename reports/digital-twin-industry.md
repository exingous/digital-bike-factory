# How real digital factories work, and what that means for our bike factory

Research date: 2026-12-21. Items marked **[unverified]** could not be confirmed from a primary source. Most numbers come from vendor or company marketing, so treat them as claims, not audited results.

## 1. What BMW actually built and what it delivers

**Strategy layer: BMW iFACTORY (29 April 2022).** BMW presented the iFACTORY master plan with three themes: LEAN (efficient, precise, flexible), GREEN (resource-optimised, circular) and DIGITAL (AI, data science, virtualisation). BMW says it is "not a one-off showpiece" but an approach for all plants, including the old Munich main plant. Debrecen is presented as its first plant planned in full accordance with iFACTORY.

**Virtual Factory (announced 21 March 2023, NVIDIA GTC).** BMW's press release, with Milan Nedeljkovic (board member for production) and Jensen Huang, states:
- Debrecen (Hungary, Neue Klasse EV plant) is "the first facility planned and validated completely virtually", built on NVIDIA Omniverse Enterprise.
- The virtual start of production happened in March 2023. Construction had only just begun, and the plant was then scheduled to open in 2025. BMW said series production would follow more than two years after the virtual start.
- The twin covers the roughly 1.4 km2 Neue Klasse production hall. It is used to optimise layouts, robot work cells and logistics in real-time, photorealistic simulation.
- It integrates existing tools instead of replacing them: Bentley MicroStation, ipolog, Siemens Process Simulate, CATIA and Autodesk Revit. It is cloud-based and cloud-agnostic.
- BMW planned to add product, quality, cost, energy and resource-consumption data later. It also planned fault localisation "within seconds" and virtual commissioning of new systems. These were stated plans in 2023, not demonstrated results.
- Since 2020 all BMW vehicle and engine plants have been 3D-scanned: more than 7 million m2 indoor and 15 million m2 outdoor (as of the 2023 release).

**FactoryExplorer (NVIDIA customer story on BMW).** This is BMW's internal planning application, built with Omniverse and OpenUSD. NVIDIA says planners make about three changes per week "across over thirty factories", and that the virtual factories span more than 1 million m2. Extensions include collision detection, a factory filter, navigation and measuring. NVIDIA also describes a synthetic-data pipeline (SORDI.ai, more than 800,000 images in 80 categories) for training vision models.

**Claimed benefit.** The "30% savings" figure is described by NVIDIA only as a projection from "optimized factory planning and highly efficient processes", with no metric defined. I found no audited figure. Some secondary summaries say "30% less planning time"; the NVIDIA page does not say that.

**What actually happened.** BMW's press releases show test vehicles rolling off the Debrecen line in November 2024. The first Neue Klasse series model (iX3) was announced for late October 2025, and BMW later issued an "officially opens" release (exact ceremony date **[unverified]**). Debrecen is described as supplied only with renewable electricity.

**Regensburg.** A GTC 2021 presentation described a real-time twin of the Regensburg plant doing production simulation and finite scheduling (reported in coverage of the 2021 NVIDIA/BMW demo). I did not find a primary 2025 Regensburg source, so any claim beyond 2021 is **[unverified]**.

**Takeaway for us.** BMW's twin is first a planning and validation twin (layout, logistics, robot cells, virtual commissioning), only later an operational one. The 3D part is the visible one, but the value claimed is in testing decisions before they cost money. Our project covers the same loop at small scale: simulate, compare policies, run what-ifs, and decide.

## 2. Other references

**Siemens (Xcelerator, Plant Simulation, Process Simulate).** Plant Simulation is a discrete-event material-flow simulator, the closest commercial relative of our engine. Siemens describes its Erlangen electronics factory calibrating Plant Simulation models against live shop-floor data, and extending twin use to planners and shift supervisors. Its "Digital Twin Composer" (Omniverse-powered) assembles simulation results into one 3D scene. I found no Amberg-specific source **[unverified]**.

**Foxconn + NVIDIA + Siemens (Guadalajara, Mexico; reported mid-2024, GTC 2025).** Foxconn built the twin with Siemens Xcelerator/Teamcenter and Omniverse to place robot arms and train robots (Isaac) in simulation before deployment. It expects more than 30% annual energy saving at the Mexico site (a Foxconn expectation, not measured) and plans to replicate the template across sites.

**Mercedes-Benz MO360.** The MO360 Data Platform (announced with Microsoft, October 2022) connects roughly 30 car plants to a cloud data platform. Mercedes reports, for example, a 30% shorter daily shop-floor meeting at Factory 56 in Sindelfingen. It is the "data backbone" model: one platform for production data, analytics and a process replica, rather than a 3D showpiece. I found no direct source tying Siemens into the MO360 architecture; Siemens' Digital Energy Twin at Factory 56 is a separate product.

**Schaeffler.** Schaeffler uses an Omniverse-based virtual collaboration platform, targets digital twins at more than half of its sites by 2030, and runs a humanoid and robot-fleet proof of concept (July 2025, with Accenture). The source material is marketing and proof of concept, so real production scale is **[unverified]**.

**Common pattern across all of them.** Each reference has (a) a data integration layer, (b) a simulation layer, (c) a decision layer (planning or scheduling) and (d) a visualisation layer. Only the visualisation layer is 3D; the first three also work without it.

## 3. Concepts and standards a credible twin should name

- **Digital model / digital shadow / digital twin (Kritzinger et al., 2018, IFAC-PapersOnLine 51(11), 1016-1022).** Classified by data flow. Model: no automatic data exchange with the physical system. Shadow: automatic one-way flow, physical to digital. Twin: automatic two-way flow, where the digital side also influences the physical one. The authors found few papers at the twin level.
- **ISO 23247 (digital twin framework for manufacturing, Part 1 overview, Part 2 reference architecture, Part 3 digital representation of manufacturing elements, 2021 onwards).** Centres on the Observable Manufacturing Element (OME): personnel, equipment, materials, processes, facilities, products. The architecture builds on the IoT reference architecture ISO/IEC 30141. Part 3 separates static from dynamic attributes. I read only catalogue pages and previews, so exact clause and domain names are **[unverified]**.
- **OPC UA.** The standard industrial machine-communication protocol (information model, browse, subscribe, methods). Machines expose typed nodes.
- **Asset Administration Shell (AAS).** The Industry 4.0 "digital twin envelope" for an asset: a shell plus submodels (nameplate, technical data, operational data). Maintained by the Industrial Digital Twin Association (IDTA). An OPC UA mapping exists (OPC 30270, built on AAS V2); a joint IDTA/OPC Foundation group works on AAS V3 mappings.
- **MQTT and Sparkplug B.** MQTT is a light publish/subscribe protocol. Sparkplug adds a topic namespace, Protobuf payloads, and state handling with birth (NBIRTH/DBIRTH) and death (NDEATH/DDEATH, via MQTT last will) certificates. Sparkplug 3.0 is also ISO/IEC 20237 (October 2023). The Sparkplug B payload format dates from the older 2.2 spec.
- **ISA-95.** Levels 0 (physical process), 1 (sensors/actuators), 2 (control: PLC/DCS), 3 (manufacturing operations: MES, scheduling) and 4 (business planning: ERP). A digital twin used for scheduling sits at level 3 and talks to levels 2 and 4.
- **KPIs real factories track.** OEE = Availability x Performance x Quality. On-time delivery (OTD, on-time-in-full). Throughput. WIP. Machine utilisation. Flow/lead time. Tardiness. MTBF (mean time between failures) and MTTR (mean time to repair). Scrap or first-pass yield.
- **Closing the loop.** Twin to decision to shop floor to twin. Sensors update the twin state, the twin evaluates options (simulation, optimisation), a decision (a schedule, a dispatch rule, a maintenance slot) is sent back to the floor, and the result comes back as new data. Without the return path it is a shadow.

## 4. What a real digital twin has that a simulation doesn't

- [ ] Continuous state sync from the physical system (not only a run from a clean start).
- [ ] A bidirectional path: decisions leave the twin and are executed or at least issued.
- [ ] Divergence detection: it notices when reality and model disagree and recalibrates.
- [ ] Model calibration against measured durations and failure rates.
- [ ] A common asset model with identity per machine and worker (AAS or OME style).
- [ ] Standard interfaces (OPC UA or MQTT) instead of a private format.
- [ ] Event-driven rescheduling when something happens (breakdown, rush order).
- [ ] Prediction (forecasts, remaining useful life) and not only replay.
- [ ] History: every state and decision is logged, replayable and auditable.
- [ ] Multiple user roles with views (planner, operator, manager).
- [ ] Validation against an independent baseline or optimum.
- [ ] Lifecycle: versioned models and data, and a way to roll back.

Our project can honestly claim: a digital model plus decision-support twin today; a digital shadow after E17 (emulator feeding the twin); and a closed-loop twin if the emulator executes the twin's dispatch decisions. We should say clearly that the "shop floor" is an emulator.

## 5. Feature ideas scaled to our bike factory

- Factory schema modelled on OME attributes (static vs dynamic) for machines, workers, orders. [core] E01
- Optional AAS-style JSON "shell" export per machine (nameplate, capabilities, live state). [stretch] E01
- Event log with a stable schema, ready for replay and audit. [core] E02
- OEE per machine (availability x performance x quality) and MTBF/MTTR in the KPI set. [core] E03
- Throughput, WIP over time, flow time and tardiness distributions. [core] E03
- Dispatch policy zoo (FIFO, EDD, SPT, critical ratio, ATC) as baselines. [core] E04
- Day generator with tunable tightness plus fixed held-out test days. [core] E05
- Run registry that stores config hash, seed and git commit with every result. [core] E05
- GA convergence log and learned-weights view. [core] E06
- Paired statistics (CIs, paired tests) in the evaluation report. [core] E07
- Scenario-as-patch format (breakdown, sick worker, rush order) with before/after over many days. [core] E08
- Minimal Streamlit or web demo with Gantt per machine. [core] E09
- REST API plus job runner with progress streaming. [core] E10
- Interactive Gantt, KPI dashboard and scenario builder in the UI. [core] E11
- Exact optimum (CP-SAT) as a benchmark with an optimality gap for each policy. [core] E12
- RL dispatcher compared on the same held-out days. [core] E13
- "Why this order?" explanation of each dispatch decision. [core] E14
- Multi-objective Pareto view (on-time vs utilisation). [stretch] E14
- Surrogate model for instant "accept this rush order?" answers. [core] E15
- Synthetic sensor data plus failure/RUL model feeding breakdown scenarios. [core] E16
- Shop-floor emulator publishing machine events over MQTT, Sparkplug-style birth/death for machines. [core] E17
- Twin state sync with divergence alerts (planned vs actual duration). [core] E17
- Event-driven rescheduling (rolling horizon) after a breakdown, with the new plan sent back to the emulator. [core] E17
- Replay mode for any past day in the live UI. [stretch] E17
- Animated 2D factory floor with machine status colours, synced to the Gantt. [core] E18
- 3D floor view. [stretch] E18
- Larger factory benchmark instances (parallel machines, setup times, shifts). [stretch] E19
- Docker compose and free-tier deployed demo. [core] E20
- Docs site with a C4 diagram, ISO 23247 / Kritzinger mapping and an ADR export. [core] E21
- A "twin maturity" page: model / shadow / twin level of each feature (this report's checklist). [core] E21
- Backlog dashboard with story-to-session prompts and GitHub issue sync. [core] E22

## 6. Sources

- BMW Group press release, 21 March 2023: https://newsroom.bmwgroup.com/global/bmw-group-at-nvidia-gtc-virtual-production-under-way-in-future-plant-debrecen
- NVIDIA blog, BMW global rollout of Omniverse: https://blogs.nvidia.com/blog/bmw-group-nvidia-omniverse/
- NVIDIA customer story, BMW Group: https://www.nvidia.com/en-us/customer-stories/bmw-group-develop/
- NVIDIA/BMW factory of the future demo (2021): https://blogs.nvidia.com/blog/nvidia-bmw-factory-future/
- BMW iFACTORY master plan (April 2022): https://www.press.bmwgroup.com/global/article/detail/T0384893EN/bmw-ifactory-lean-green-digital-master-plan-for-the-production-of-the-future
- BMW Debrecen test vehicles: https://www.press.bmwgroup.com/global/article/detail/T0446417EN/bmw-group-plant-debrecen-picks-up-the-pace-as-first-neue-klasse-test-vehicles-roll-off-production
- BMW Debrecen opening: https://www.press.bmwgroup.com/global/article/detail/T0453043EN/
- NVIDIA blog, Foxconn: https://blogs.nvidia.com/blog/foxconn-digital-twin-ai
- Mercedes-Benz MO360 data platform: https://group.mercedes-benz.com/company/production/production-network/mo360-data-platform.html
- Microsoft/Mercedes (Oct 2022): https://news.microsoft.com/2022/10/12/mercedes-benz-and-microsoft-collaborate-to-boost-efficiency-resilience-and-sustainability-in-car-production/
- NVIDIA case study, Schaeffler: https://www.nvidia.com/en-us/customer-stories/schaeffler/
- Siemens Tecnomatix blog: https://blogs.sw.siemens.com/tecnomatix/driving-production-flow-and-virtual-commissioning-with-plant-simulation-process-simulate/
- Kritzinger et al. 2018, DOI 10.1016/j.ifacol.2018.08.474; summary at https://arxiv.org/pdf/1911.01276
- ISO 23247 previews: https://webstore.ansi.org/preview-pages/ISO/preview_ISO+23247-1-2021.pdf and https://knowledge.bsigroup.com/products/automation-systems-and-integration-digital-twin-framework-for-manufacturing-reference-architecture/standard
- OPC 30270 (AAS mapping): https://reference.opcfoundation.org/specs/OPC-30270/1 ; IDTA/OPC working group: https://opcfoundation.org/about/working-groups/view/38
- Sparkplug spec: https://www.eclipse.org/tahu/spec/sparkplug_spec.pdf ; ISO/IEC 20237 note: https://newsroom.eclipse.org/news/community-news/beyond-mqtt-how-sparkplug-transforms-raw-data-business-value
- ISA-95 layers (Siemens): https://www.sw.siemens.com/en-US/technology/isa-95-framework-layers/ ; OPC Foundation ISA-95 note: https://reference.opcfoundation.org/specs/OPC-10030/4.2.3
- OEE: https://en.wikipedia.org/wiki/Overall_equipment_effectiveness

Not verified: BMW "30% less planning time" as a measured result; Regensburg beyond 2021; exact Debrecen opening date; Siemens Amberg; Siemens role in MO360; Schaeffler production-scale humanoids; ISO 23247 clause wording; MTBF/MTTR definitions (standard textbook, no primary source fetched).
