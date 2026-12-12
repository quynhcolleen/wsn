# Plan: Multi-hop Routing in Wireless Sensor Networks (Assignment 15)

Self-contained project plan. It carries the full context, locked decisions, models, protocol specs, architecture, experiment design, metrics, and an 8-sprint schedule, so it can be handed to a person or a coding agent with no other document.

- All eight sprints are complete. [Review and fixes](SPRINT_REVIEW.md) · [Vietnamese report](REPORT.md) · [Print PDF](REPORT.pdf) · [Slides](slides.pdf) · [PowerPoint with notes](slides.pptx) · [Defense script](DEFENSE.md)
- Timeline: 8 sprints x 2 days = D1 to D16 (about 2.3 weeks)
- Report language: Vietnamese. Code, comments, identifiers and this plan: English.

---

## 0. How to use this file

1. Read sections 1 to 3 for context and what is already decided.
2. Sections 4 to 8 are the technical spec (models, protocols, architecture, experiments, metrics).
3. Section 9 is the sprint plan. Work sprint by sprint. A sprint is not done until its "Done when" checks pass.
4. Section 10 lists known pitfalls. Section 11 says how to read results.
5. Numbers marked **(illustrative)** come from hand calculation or one small demo topology. They set expectations and are **not** project results. Real results must come from the simulator.
6. Numbers marked **(placeholder)** are tentative defaults to be tuned in Sprint 6.

---

## 1. Context and goal

### 1.1 The assignment (translated from Vietnamese)

> **Topic 15. Multi-hop routing in wireless sensor networks**
> - **Objective / deployment:** Deploy a specified or self-proposed routing protocol/algorithm for WSN; model transmission/reception energy and connectivity loss due to battery depletion.
> - **Parameters to survey:** number of nodes; sink position; data rate; initial energy.
> - **Evaluation criteria:** PDR, delay, energy consumption, lifetime until the first node dies.
> - **Special requirement:** compare against baselines such as shortest-hop / energy-aware; ARPEES may be used only when the documentation is clear and verifiable.

### 1.2 Project goal

Build a Python discrete-event simulator of a multi-hop WSN and compare four routing protocols under the same topology, energy model and seeds:

| Protocol | Role |
|---|---|
| Shortest-hop | Baseline |
| MTE (Minimum Transmission Energy) | Baseline (energy-aware in the sense of transmission cost) |
| AODV (simplified) | Baseline, reactive, no energy awareness |
| GEAR-based | Self-proposed, based on GEAR: distance plus residual energy |

### 1.3 Research question and hypotheses

**Question.** Does choosing the next hop by a weighted mix of distance to the sink and residual energy extend lifetime (first node death, FND) compared with the baselines, while keeping PDR and delay acceptable, and at which weight alpha?

- **H1.** GEAR-based gives longer FND than shortest-hop and MTE at intermediate alpha.
- **H2.** PDR is close across protocols under an ideal channel; differences appear mainly when nodes start dying or when holes occur.
- **H3.** GEAR-based may trade a little delay (slightly longer paths for some sources) for lifetime.
- **H4.** AODV pays extra control energy, but in a static network with cached routes this is small until nodes start dying.

These are hypotheses to test, not conclusions. A refuted hypothesis is still a valid result.

---

## 2. Decisions

### 2.1 Locked

| Topic | Decision |
|---|---|
| Language / stack | Python 3.11+, SimPy, NetworkX, NumPy, pandas, matplotlib, PyYAML, pytest. SciPy for paired tests (`ttest_rel`, `wilcoxon`) |
| Protocol set | Shortest-hop, MTE, AODV (simplified), GEAR-based. ARPEES is **not** used (no clear, verifiable documentation found; say so in the report) |
| Presentation | Report plus matplotlib charts |
| Primary lifetime metric | FND (first node dies); HND as a supplement |
| Statistics | 30 seeds per configuration, 95% confidence intervals, paired comparison on shared seeds |
| Schedule | 8 sprints of 2 days (D1 to D16) |

### 2.2 Assumptions to state in the report

- Ideal MAC: no collisions, no random packet loss (optional `p_loss` parameter if required).
- Static nodes and sink. Sink has unlimited energy and receives without queueing.
- Unicast data: only the intended receiver pays E_Rx (no overhearing).
- Broadcast (RREQ, HELLO): every neighbor within R pays E_Rx once.
- Node positions are known (needed for GEAR-based).
- AODV is a simplified version, see 5.3 for exactly what is cut.
- A node dies when E_res <= 0 after a deduction. The transmission that caused death still completes. Dead nodes are removed from the network and must never be chosen as next hop.

### 2.3 Sprint 6 configuration

Five-seed tuning selected alpha = 0.25, `theta` = 0.2 of E0, `PENALTY` = 0.2, HELLO interval H = 5 rounds, `hello_bits` = 64 and `TTL` = 20. Bitrate stays 250 kbps, radius R = 25 m and area 100 x 100 m. These are preliminary choices for Sprint 7's 30-seed comparison and alpha sweep in steps of 0.1, not a claim of statistical significance. See the Sprint 6 results below.

---

## 3. Background in brief

- **WSN.** Many small battery-powered nodes with short-range radios report to a sink. The radio is usually the dominant energy consumer, so who forwards a packet decides network lifetime.
- **Convergecast.** All nodes send periodically to one sink. Nodes near the sink forward everyone else's traffic.
- **Energy hole (hotspot).** Nodes around the sink drain first. When that ring dies the sink is cut off even though far nodes still have energy. FND is therefore set by the weakest node, not the average.
- **Two sources of load imbalance.** Structure (distance to the sink, unavoidable) and route choice (many nodes picking the same parent, which a protocol can fix). GEAR-based targets the second one.
- **Three conflicting goals.** Low total energy, long lifetime (load balance), high PDR with low delay.

---

## 4. Models

### 4.1 Radio energy (first-order model, as in LEACH)

```
E_Tx(k, d) = k * E_elec + k * eps_fs * d^2     if d <  d0
E_Tx(k, d) = k * E_elec + k * eps_mp * d^4     if d >= d0
E_Rx(k)    = k * E_elec
d0         = sqrt(eps_fs / eps_mp)
```

| Parameter | Reference value |
|---|---|
| E_elec | 50 nJ/bit |
| eps_fs | 10 pJ/bit/m^2 |
| eps_mp | 0.0013 pJ/bit/m^4 |
| d0 | about 87.7 m (derived) |
| k (data packet) | 4000 bit |

All units are SI (joules, meters, seconds, bits) everywhere in code.

**Worked example (hand calculation).** k = 4000, d = 30 m: electronics 200 uJ plus amplifier 36 uJ, so E_Tx = 236 uJ; E_Rx = 200 uJ. A relay spends 436 uJ per forwarded packet. At short range the electronics term is about 85% of E_Tx.

### 4.2 Per-hop cost

`w(i, j) = E_Tx(k, d_ij) + E_Rx(k)`. Symmetric in i, j. Used as edge weight for MTE.

### 4.3 Optimal hop count (analysis)

For a straight line of length D split into n equal hops, sensor energy per packet is `n*E_Tx(k, D/n) + (n-1)*E_Rx(k)`. The sink pays no reception cost. These hand calculations assume that a relay is available at each required position.

| D | Best n without range limit | Energy per packet | Best n at R = 25 m | Energy per packet |
|---|---:|---:|---:|---:|
| 100 m | 1 | 720 µJ | 4 | 1,500 µJ |
| 200 m | 3 | 1,533 µJ | 8 | 3,200 µJ |
| 300 m | 4 | 2,300 µJ | 12 | 4,900 µJ |

The 66.7 m and 75 m hops in the last two unrestricted examples arise from integer hop counts. To see the continuous optimum, write `d = D/n` and minimize the distance-dependent cost per bit per meter. It is `2*E_elec/d + eps_fs*d` below d0 and `2*E_elec/d + eps_mp*d^3` from d0 onward. The final sink correction is constant for a fixed D. The first expression decreases throughout its valid range and the second increases throughout its range. They meet at **d0 ≈ 87.7 m**.

At R = 25 m, electronics dominate. For a single 4,000-bit packet over 100 m, the simulator ledger charges 1,500 µJ for four 25 m hops and 1,880 µJ for five 20 m hops. On a random graph, MTE and shortest-hop often choose the same number of hops. The radio costs of equal-hop paths can still differ. The [seed 7 comparison](#s4-d7-8-mte-and-aodv) shows how those choices change relay load.

### 4.4 Lifetime

- **FND:** time (and round index) when the first node dies. Primary metric.
- **HND:** half of the nodes dead. Supplement.
- **Round** = one packet-generation period T for all nodes; `round = t / T`. Report FND in both seconds and rounds.

### 4.5 Traffic, MAC and timing

- Every node generates one 4000-bit packet every T seconds (T in {1, 5, 10}).
- Transmit time = k / bitrate (250 kbps gives 16 ms per packet).
- Each node has one radio serving one packet at a time (`simpy.Resource(capacity=1)`), FIFO queue. Queueing at hotspots is what creates delay growth.
- The fixed AODV message formats occupy six 32-bit words for [RREQ](https://datatracker.ietf.org/doc/html/rfc3561#section-5.1) and five for [RREP](https://datatracker.ietf.org/doc/html/rfc3561#section-5.2). The simulator charges 192 and 160 bits, respectively, excluding extensions and lower-layer headers. GEAR uses a configurable 64-bit HELLO.

### 4.6 Topology

- N nodes uniform random in A x A. Sink at the center (50, 50) or outside the edge.
- Neighbors: distance <= R. Expected neighbor count about `pi * R^2 * N / A^2`. For A = 100, R = 25: N = 50 gives 9.8, N = 100 gives 19.6, N = 200 gives 39.3 (edge nodes have fewer).
- **Always check connectivity** (`nx.is_connected`), regenerate if disconnected (max 100 tries, then raise a clear error). Otherwise PDR < 1 for structural reasons.

### 4.7 Illustrative numbers (not results)

One demo topology (N = 100, R = 25 m, sink at center, shortest-hop, seed 7, E0 = 0.5 J, data-only energy):
- 13 nodes in the ring around the sink; the busiest forwarded 27 packets per round, nodes outside the ring forwarded about 0.64 on average.
- Estimated first death about 44 rounds; average ring-1 node about 170 rounds; edge nodes about 1000 rounds.

AODV overhead estimate: one 192-bit RREQ broadcast at R = 25 m costs about 10.8 uJ to send and 9.6 uJ to receive per neighbor. One full flood over 100 nodes is about 15 to 20 mJ; 100 sources flooding once is about 2 J, roughly 4% of the 50 J initial network energy. Re-discovery after node deaths will add to this.

---

## 5. Protocol specifications

All protocols implement the same interface (section 6.2) and must use the **same tie-break rule** where applicable (pick the nearest candidate; if still tied, lowest id).

### 5.1 Shortest-hop

BFS from the sink on the alive-node graph; recompute when a node dies. Next hop = neighbor with `hop - 1`, nearest first.

```python
def build_hops(G, sink, alive):
    hop = {sink: 0}
    queue = [sink]
    while queue:
        u = queue.pop(0)
        for v in G[u]:
            if v not in hop and alive[v]:
                hop[v] = hop[u] + 1
                queue.append(v)
    return hop

def next_hop(v):
    cands = [u for u in nbr[v] if alive[u] and hop[u] == hop[v] - 1]
    return min(cands, key=lambda u: (dist(v, u), u))
```

Needs: connected graph, alive flags. No positions or energy needed.

### 5.2 MTE

Dijkstra from the sink with edge weight `w(i, j) = E_Tx(k, d_ij) + E_Rx(k)`. Recompute when a node dies. Static: ignores residual energy.

```python
for i, j in G.edges:
    G[i][j]["w"] = e_tx(K, dist(i, j)) + e_rx(K)
paths = nx.single_source_dijkstra_path(G, sink, weight="w")
# paths[v] is sink -> ... -> v ; next_hop(v) is the second-to-last element
```

**Pitfall:** omitting E_Rx, or using d^2 alone, makes MTE choose many short hops because sum of d^2 shrinks when you split. The per-hop electronics term must be in the weight.

### 5.3 AODV (simplified)

When a source has no valid route, it floods an RREQ. Each reachable sensor broadcasts a given request once. The sink only replies, sending a unicast RREP along the first-arrival path. The source caches the path and its expiry time. A relay outside the current path drops an old packet without invalidating the replacement route.

```
on_send(src, pkt):
    if route[src] is None or expired(route[src]):
        discover(src)
    forward pkt along route[src].next_hop

discover(src):
    broadcast RREQ(id, src, hop=0)       # each node processes each id once
    sink unicasts RREP back along the first RREQ path
    route[src] = (next_hop, hop_count, expire_at)

on_node_death(x):
    for every source whose route contains x: delete route (RERR)
```

A broadcast costs one E_Tx at range R for the sender and one E_Rx for every live sensor neighbor. RREP is unicast per hop. All control energy goes to the `ctrl` ledger, separate from `data`.

The diagnostic `aodv_one_flood_j` estimates a complete RREQ flood on the initial topology, averaged equally over sources. Remove the sink from the graph. For each source, count one TX per sensor and two RX per undirected edge in that source's connected component. Actual charges come from completed transmissions and receptions, including partial floods at the cutoff.

Cut relative to RFC 3561 (list this in the report): no full sequence-number handling, no local repair, no HELLO link maintenance, route timeout is a constant. Chooses the first-arrival (about minimum-hop) path.

### 5.4 GEAR-based (self-proposed)

Idea from GEAR (Yu, Govindan, Estrin): estimated cost `c = alpha * d + (1 - alpha) * e` with normalized distance to the target and normalized consumed energy, plus a *learned cost* to route around holes. This project uses a reduced version.

At node i, candidates are alive neighbors j closer to the sink than i and above the energy threshold:

```
c_i(j) = alpha * d(j, sink) / d(i, sink)  +  (1 - alpha) * (1 - e_est[i][j] / E0)  +  h[j]
```

- `alpha = 1`: distance only, close to greedy geographic routing (GPSR without perimeter).
- `alpha = 0`: pick the highest-energy neighbor among those closer to the sink.
- `h[j]`: learned penalty, raised when j was a dead end.

```python
def next_hop(i, pkt):
    d_i = dist(i, sink)
    fwd = [j for j in nbr[i]
           if alive[j] and dist(j, sink) < d_i
           and e_est[i][j] / E0 >= theta]
    if not fwd:                                  # hole, or all candidates weak
        fwd = [j for j in nbr[i] if alive[j] and j not in pkt.visited]
        h[i] += PENALTY                          # learned cost: avoid i next time
    pkt.visited.add(i)
    def cost(j):
        return (alpha * dist(j, sink) / d_i
                + (1 - alpha) * (1 - e_est[i][j] / E0) + h[j])
    return min(fwd, key=lambda j: (cost(j), dist(i, j), j)) if fwd else None
```

- Each receiver i keeps its own `e_est[i][j]`, initially E0. Both the threshold and cost use that estimate; the live-node filter still uses actual node status. The sink's normalized energy is always 1, including tests with infinite batteries (no `inf / inf`).
- Sprint 6 creates HELLO snapshots every H integer rounds, first at round H (round 1 starts at t = T). Each live sensor queues a broadcast; the sink never sends HELLO. HELLO uses the same FIFO radio, completion ordering and centralized control ledger as AODV, with airtime `hello_bits / bitrate_bps`.
- Estimates change only after a completed reception. Advertising at creation or transmission start would reveal information before the receiver could know it. Snapshots remain stale between receptions, by roughly H rounds plus queueing and airtime; under congestion H is not a strict age bound. A shorter H provides fresher estimates but costs more control energy and radio time; a longer H saves overhead but routes on older battery information.
- Queued or unfinished HELLOs at cutoff never update estimates or consume energy. Completed transmissions at cutoff are charged, including the transmission that exhausts a battery. A receipt records live receivers before the RX debit, so even a receiver killed by this reception completes it; dead nodes remain excluded from routing.
- Loop protection: `pkt.visited` plus `pkt.ttl`.
- Parameters: `alpha`, `theta`, `PENALTY`, `H`, `TTL`.

**Implementation notes (Sprint 5).** `gear_lite.py` refines the sketch above in three ways:
- The sink has unlimited energy, so its energy fraction counts as 1 instead of producing an infinite cost term.
- If no forward neighbor is above `theta`, the node first uses weaker forward neighbors and only then detours to any unvisited live neighbor (raising `h[i]` by `PENALTY`). Detouring straight away caused many TTL and hole drops at low alpha.
- A node with no usable neighbor sets `h[i] = inf`, so later packets never pick it as a forward hop, and the packet is dropped with reason `hole`. A finite penalty alone cannot steer packets away when the dead end is the only forward candidate.

### 5.5 Comparison

| | Shortest-hop | MTE | AODV | GEAR-based |
|---|---|---|---|---|
| Needs positions | No | Yes (distances) | No | Yes |
| Control messages | None (recompute on death) | None | RREQ and RREP, with direct cache invalidation on death | HELLO |
| Uses residual energy | No | No | No | Yes |
| Adapts when a node weakens | No | No | Only on route failure | Yes |

### 5.6 Possible extensions (only if time remains)

LEACH multi-hop (clustering representative, easiest of the clustering family) and GPSR (reference point for GEAR-based ablation). Not in scope for the 16 days.

---

## 6. Architecture

### 6.1 Repository layout

```
.
├── README.md
├── plan.md
├── requirements.txt
├── configs/
│   ├── base.yaml
│   └── scenarios/
├── src/
│   ├── radio.py            # e_tx, e_rx, constants
│   ├── network.py          # Node, topology, neighbors, spend_* ledger
│   ├── metrics.py          # PDR, delay, energy (data/ctrl), FND/HND
│   ├── timing.py           # completion order and event priorities
│   ├── protocols/
│   │   ├── base.py         # Protocol interface
│   │   ├── shortest_hop.py
│   │   ├── mte.py
│   │   ├── aodv.py
│   │   └── gear_lite.py
│   ├── run.py              # one scenario, writes CSV
│   ├── sprint6.py          # paired trial runs, alpha sweeps and one-factor tuning
│   ├── sprint7.py          # experiment command line
│   ├── sprint7_batch.py    # paired groups and resumable checkpoints
│   ├── sprint7_analysis.py # statistics, provenance and publication
│   └── plots.py            # CSV -> figures with 95% CI
├── results/                # historical measurements and summaries
├── reproduced/             # local replay output, ignored by Git
├── figures/
└── tests/
```

### 6.2 Protocol interface

```python
class Protocol:
    def setup(self, net): ...                    # initial routing state
    def next_hop(self, node, pkt): ...           # neighbor id, or None to drop
    def prepare_route(self, node, pkt, env, send_control): ...  # optional discovery event
    def forwarding_hop(self, node, pkt, now): ...              # next hop at transmission time
    def on_node_death(self, net, node): ...      # update state when a node dies
    def on_round(self, net, now, *, round_index, env, send_control): ...
```

### 6.3 Event model (SimPy)

The [event loop](src/run.py) uses a shared round clock and one FIFO transmit queue per node. [Event priorities](src/timing.py) determine what happens at the same instant.

1. At each multiple of T before the cutoff, every live sensor generates a packet. Its generation timestamp is exact. Source data requests the radio before the round's HELLO transmissions.
2. When the sender acquires the radio, it checks the route. An AODV source that needs discovery releases the radio, waits for discovery and rejoins the queue. The sender chooses the next hop only when ready to transmit.
3. A hop finishing after `bits / bitrate_bps` incurs its TX and RX charges. The packet consumes one TTL unit and records the receiver in its path and visited set.
4. At the same timestamp, finish transmissions before recording outcomes. Reaching the sink counts as delivery even on the final TTL hop. A dead relay or an exhausted TTL ends the packet with the corresponding reason. Subtract the exact generation time from the arrival time before converting the delay to seconds.
5. A first death or a fixed cutoff stops new work. Process all completions at that instant. Queued and unfinished transmissions still count as pending and incur no charge for the unfinished hop.

### 6.4 Energy accounting rules

- In [network.py](src/network.py), `spend_tx`, `spend_rx` and `spend_broadcast` use a single debit helper. It caps each charge at the remaining battery and records the same amount under `data` or `ctrl`. The sink is exempt.
- The helper marks depleted nodes dead and records death times. The event loop notifies the protocol via `on_node_death`.
- Across sensors, `sum(E0 - E_res)` must equal the sum of the data and control ledgers within 10⁻⁹ J.

### 6.5 Data structures

- **Node:** id, position, E_res, alive, neighbor list, radio resource.
- **Packet** stores the source ID, exact generation time, bits, TTL, path, visited nodes and any protocol-specific drop reason. Hop count is `len(path) - 1`.
- **Metrics:** counters, delay list, energy ledger split by `data`/`ctrl`, drop reasons (`hole`, `ttl`, `dead`, `no_route`).

### 6.6 Reproducibility and performance

- `numpy.random.default_rng` from `SeedSequence(seed).spawn(2)`: stream 0 for topology, stream 1 for traffic and protocol decisions. Same seed gives the same topology for every protocol.
- Save config and seed with every CSV row. Run seeds in parallel with `multiprocessing.Pool`.
- Rough size: about 1e5 events per run, seconds to tens of seconds (estimate; measure in Sprint 3).

---

## 7. Experiment design

### 7.1 Scenario matrix

| Factor | Levels | Default |
|---|---|---|
| Nodes N | 50, 100, 200 | 100 |
| Sink position | center (50, 50), outside the east edge (110, 50) m | center |
| Send interval T | 1, 5, 10 s | 5 s |
| Initial energy E0 | 0.5 J, 2 J | 0.5 J |
| Radius R | 25 m throughout Sprint 7, with 40 and 60 m available for a future sweep | 25 m |
| alpha (GEAR-based) | 0 to 1 step 0.1 in the sensitivity analysis | 0.25 in the main comparison |
| Protocol | shortest-hop, MTE, AODV, GEAR-based | all four |

**Run counts.** Full factorial over N, sink, T, E0 would require 36 configs x 4 protocols x 30 seeds = 4320 lifetime runs. The planned one-factor-at-a-time design uses 7 configs x 4 protocols x 30 seeds = **840 lifetime runs**. The alpha sweep adds 11 levels x 30 seeds = 330 GEAR-based lifetime runs on the default scenario. Count the shared-window reruns in section 7.4 separately.

### 7.2 Fairness

Use the same topology, seed, energy model, tie-break rule, and metric definitions for all protocols. Include control energy in total energy and report it separately.

### 7.3 Statistics

Each configuration uses 30 seeds. The mean has a 95% CI of mean +/- t * s / sqrt(30), with t about 2.045 (29 degrees of freedom). Test the 21 paired GEAR-minus-baseline FND contrasts and apply Holm correction. Highlight the strongest observed baseline per scenario. Report a Wilcoxon sensitivity check for markedly skewed paired differences, as defined in Sprint 7.

### 7.4 Stop condition and measurement window

For each Sprint 7 scenario and seed, first run each protocol to its own FND and report those lifetimes separately. Use the earliest FND in the comparison as the common cutoff. Rebuild the same seeded topology for each protocol and rerun through that cutoff to measure PDR and delay over the same interval. Record the common cutoff with those measurements.

Count transmissions finishing at the cutoff and include pending packets in the PDR denominator. Calculate mean delay from delivered packets. Sprint 4 CSVs are single-run snapshots through each protocol's own FND. Report energy per delivered packet using the energy and delivery count from the same run.

### 7.5 Alpha sweep

On the default scenario sweep alpha from 0 to 1 in steps of 0.1, with 30 seeds each. Plot FND, PDR and delay for every level. Require a mean common-window PDR of at least the best sweep baseline's mean PDR minus one percentage point. Among eligible levels maximize mean FND, breaking ties by higher PDR and then lower alpha.

### 7.6 Validation tests (minimum)

| Test | Expectation |
|---|---|
| Two sensors, one packet | Energy equals `E_Tx + E_Rx` between sensors. A hop to the sink costs the sensor only `E_Tx`. |
| Straight chain | Shortest-hop visits nodes in order; hop count correct |
| Energy conservation | Sum of consumed energy equals ledger total |
| No loops | Every packet path is a simple path |
| Reproducibility | Same config and seed give identical output |
| Infinite energy, connected chain, sufficient TTL and time to drain queues | PDR = 1 for all protocols |
| Radio | k = 4000, d = 30 gives 236 uJ; branches agree at d0; E_Tx monotone in d |

---

## 8. Metrics and outputs

| Metric | Definition | Notes |
|---|---|---|
| PDR | packets received / packets generated in the measurement window | Includes pending packets in the denominator. See section 7.4 for the cutoff. |
| End-to-end delay | mean (t_receive - t_generate) of packets delivered in the measurement window | Includes queueing and transmit time at every hop |
| Total energy | Sum of E0 − E_res across sensors at the run's cutoff | Use own FND for lifetime and the shared cutoff for common-window runs. Split `data` / `ctrl`. |
| Energy per packet | total energy / packets received | Fair when PDR differs |
| FND | round and seconds when the first node dies | Primary |
| HND | when half the nodes are dead | Supplement |
| Mean hops | mean hop count of delivered packets | Explains delay and energy |
| Load balance | std of E_res, or Jain index `(sum x)^2 / (N * sum x^2)` with x = energy spent per node | J near 1 is even |
| Control overhead | control bits / data bits | AODV, GEAR-based |

### 8.1 Plots

- One chart per metric with 95% CI error bars, versus N and versus T.
- Alpha sweep (FND, PDR, delay vs alpha).
- Heat map of residual energy by position at the same time point for each protocol (makes the energy hole visible).
- Optional: PDR versus time.
- Every figure states the number of seeds, confidence level and scenario.

### 8.2 CSV schema (one row per run)

| Columns | Meaning |
|---|---|
| run_id, protocol, seed | Identity |
| n_nodes, sink_pos, T, e0, radius, alpha | Scenario parameters |
| pdr, delay_mean_s, hops_mean | Network metrics |
| e_total_j, e_per_pkt_j, e_ctrl_j | Energy, data and control separated |
| fnd_round, fnd_s, hnd_round | Lifetime |
| jain_energy, std_eres | Load balance |
| drops_hole, drops_ttl, drops_dead, drops_no_route | Drops by reason |
| config_json | Effective scenario configuration, including the selected protocol and resolved AODV settings when applicable |

### 8.3 Sample config

```yaml
seed_list: [0, 1, 2]          # Sprint 6 and 7 runners supply their own seed sets
n_nodes: 100
area: [100, 100]
sink: [50, 50]
radius_m: 25
e0_joule: 0.5
packet_bits: 4000
bitrate_bps: 250000
send_interval_s: 5
ttl: 20
radio:
  e_elec: 5.0e-8
  eps_fs: 1.0e-11
  eps_mp: 1.3e-15
protocol: gear_lite
gear_lite:
  alpha: 0.25
  energy_threshold: 0.2       # fraction of E0
  penalty: 0.2
  hello_every_rounds: 5
  hello_bits: 64
```

---

## 9. Sprint plan (D1 to D16)

Overview:

| Sprint | Days | Goal | Risk |
|---|---|---|---|
| S1 | D1-2 | Energy model, config, test scaffold | Low |
| S2 | D3-4 | Connected topology, seeded reproducibility | Low |
| S3 | D5-6 | SimPy engine, metrics, shortest-hop to CSV | Medium |
| S4 | D7-8 | MTE and simplified AODV | Medium |
| S5 | D9-10 | GEAR-based core: cost, holes, loops | **High** |
| S6 | D11-12 | HELLO, trial runs, tune and freeze | Medium |
| S7 | D13-14 | Bulk runs, plots, significance tests | Medium |
| S8 | D15-16 | Report, slides, defense prep, reproducibility check | Low |

### S1 (D1-2): Energy model and config

Tasks
- Create repo, `requirements.txt`, directory tree from 6.1.
- `radio.py`: constants, `d0`, `e_tx(k, d)`, `e_rx(k)`. All SI units.
- `configs/base.yaml` and `load_config` that errors clearly on missing required keys.
- `tests/test_radio.py`: (a) k = 4000, d = 30 m gives 236 uJ; (b) E_Rx = 200 uJ; (c) both branches equal at d0; (d) E_Tx increases monotonically with d.

Deliverable: `radio.py`, sample config, radio tests.
Done when: `pytest` green; `python -m src.radio` prints an E_Tx-vs-d table.

### S2 (D3-4): Topology

Tasks
- `network.py`: `Node` and `build(cfg, rng)`: place N nodes uniformly in A x A, sink per config.
- Neighbors by NumPy distance matrix (distance <= R); store in a NetworkX graph with edge attribute `d`.
- Check `nx.is_connected`; regenerate up to 100 times, else raise an error naming N, R, A.
- Split RNG streams with `SeedSequence.spawn`: topology vs traffic/protocol.
- Tests: same seed gives same coordinates; mean neighbor count close to `pi R^2 N / A^2` (within about 30%, placeholder tolerance); 100 consecutive topologies are connected. Plot one topology to eyeball.

Deliverable: `network.py`, topology tests, one sample topology figure.
Done when: tests green and 100 connected topologies generate for N = 50, 100, 200.

### S3 (D5-6): Engine and shortest-hop

**D5. Routing and metrics**

- Reuse the topology builder and seeded random streams from Sprint 2. Compute shortest-hop distances with BFS from the sink over live nodes. Rebuild after a death and choose a neighbor one hop closer, ordered by edge distance and then node ID.
- Use the configured radio coefficients in the network's TX and RX helpers. Debit at most the available energy, record the debit in the data or control ledger, and record the first death. The sink receives without an energy charge.
- Count generated, delivered, and dropped packets. Calculate delay and hop count from deliveries, and calculate lifetime in rounds as `fnd_s / send_interval_s`.

**D6. SimPy and CSV**

- Generate one packet per live sensor every `T` seconds, starting at `T`. A shared round clock starts independent forwarding processes. Select the next hop after acquiring the sender's FIFO radio. Spend energy when the hop finishes. Count a packet that reaches the sink on its final TTL hop as delivered.
- Complete the hop that causes the first death and record its outcome before stopping. Include pending packets in the PDR denominator. Use an optional simulation time limit for tests with unlimited energy.
- Export one row following section 8.2, with a stable run ID and blank values for undefined metrics. Record the wall-clock duration separately.

Run this command from the repository root. The launcher sets up the environment, runs the checks, and writes a seed 7 shortest-hop demo to `results/sprint3_demo.csv`. Use `py -3` in PowerShell or `python3` on systems where Python is installed under that name.

```sh
python -m src.bootstrap
```

**Acceptance.** Verify simple paths on the five-vertex chain, a four-hop delay of 64 ms with an idle radio, FIFO at a relay, PDR of 1 with unlimited energy, energy conservation, the distance/ID tie-break, and death handling on the final hop. Check the full suite and compare the CSV bytes from two runs with the same configuration and seed.

**Result.** All 43 tests passed. The archived CSV below was refreshed at the end of Sprint 4. The two Sprint 3 seed 7 runs for 100 nodes took 0.338 s and 0.328 s, and produced identical CSV bytes. FND was 230.064 simulated seconds, or 46.0128 rounds. [Sprint 3 CSV](results/sprint3_shortest_hop_seed7.csv)

### S4 (D7-8): MTE and AODV

Tasks
- `protocols/mte.py`: edge weight `E_Tx + E_Rx`, `nx.single_source_dijkstra_path`, recompute on death, same tie-break as shortest-hop.
- `protocols/aodv.py`: route table `{src: (next_hop, hops, expire)}`; `discover(src)` as RREQ flood (each node handles each `rreq_id` once) plus RREP back along the path.
- Control energy: per broadcast one E_Tx at range R for the sender and one E_Rx for every neighbor, written to the `ctrl` ledger.
- `on_node_death` deletes routes through the dead node (RERR); next send re-discovers.
- Tests: MTE on a small grid matches the hand-computed path; number of RREQ rebroadcasts equals the number of reachable nodes; routes removed on node death; `ctrl` > 0 only for AODV.
- Run MTE vs shortest-hop on the same topology and print mean hops and energy per packet (expected to be close, see 4.3).

Deliverable: three baselines on the same topology and seed.
Done when: AODV control energy is reported separately and the MTE vs shortest-hop result is explained.

**Seed 7 results.** All three baselines used the same 100-node topology, centered sink, 25 m radio range, 5 s send interval, and 0.5 J initial battery per sensor. Each row describes the run through that protocol's own first node death. The two CLI runs per protocol produced identical CSV bytes.

| Protocol | PDR | Mean delay (ms) | Mean hops | First death (s) | First death (rounds) | Energy per delivery (mJ) | Control energy (J) |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Shortest-hop](results/sprint3_shortest_hop_seed7.csv) | 98.80% | 118.51 | 2.2244 | 230.064 | 46.0128 | 0.7300 | 0 |
| [MTE](results/sprint4_mte_seed7.csv) | 99.96% | 79.79 | 2.2296 | 415.208 | 83.0416 | 0.7235 | 0 |
| [AODV](results/sprint4_aodv_seed7.csv) | 99.43% | 107.42 | 2.2263 | 270.128 | 54.0256 | 1.0199 | 1.553 |

At 25 m, radio electronics dominate each hop's energy cost. MTE kept the same initial hop count for all 100 sources and changed the path for 40. Node 21 died first in both runs. On the initial routes it relayed for 26 other sources under shortest-hop and 14 under MTE. The lighter relay load helps explain why first death came later on this seed even though energy per delivery stayed close. AODV used 1.553 J for control transmissions and receptions, about 28.4% of its total energy.

Run this Bash block from the repository root after `make setup`. It exports the Sprint 4 source and configuration at `c39f7fa` into a temporary directory and checks each output against the saved CSV. It leaves the working tree and the archives intact.

```bash
(
    set -eo pipefail
    project_python="$PWD/.venv/bin/python"
    saved="$PWD/results"
    replay_dir=$(mktemp -d)
    git archive c39f7fa src configs | tar -x -C "$replay_dir"
    cd "$replay_dir"
    for protocol in shortest_hop mte aodv; do
        file="sprint4_${protocol}_seed7.csv"
        if [ "$protocol" = shortest_hop ]; then file="sprint3_shortest_hop_seed7.csv"; fi
        "$project_python" -m src.run --config configs/base.yaml --protocol "$protocol" --seed 7 --output "$file"
        cmp "$file" "$saved/$file"
    done
    printf 'All three CSVs match. Copies are in %s\n' "$replay_dir"
)
```

### S5 (D9-10): GEAR-based core (highest risk)

Tasks
- `protocols/gear_lite.py`: `next_hop` as in 5.4 (forward-progress set, cost, theta). Temporarily use `e_est = e_res` (no HELLO yet).
- Hole handling: fall back to unvisited neighbors and raise `h[i]` by PENALTY; packets carry `visited` and `ttl`.
- Count drops by reason: `hole`, `ttl`, `dead`.
- Tests: alpha = 1 on a small grid gives the greedy path; a hand-built topology with a dead-end pocket shows the packet escapes or is dropped with the correct reason; all paths simple.
- Compare FND with shortest-hop on 5 seeds at alpha = 0.5 (trend only).

Deliverable: GEAR-based runs a full scenario.
Done when: no loops and every dropped packet has a recorded reason.

**Five-seed results.** 100 nodes, centered sink, 25 m range, 5 s interval, 0.5 J per sensor, alpha = 0.5, instantaneous residual energy (HELLO comes in Sprint 6). Each run stops at that protocol's own first node death.

| Seed | Shortest-hop FND (rounds) | MTE FND (rounds) | GEAR-based FND (rounds) |
|---|---:|---:|---:|
| 0 | 62.0 | 78.0 | 191.0 |
| 1 | 77.0 | 125.0 | 247.1 |
| 2 | 68.0 | 97.0 | 191.0 |
| 3 | 69.0 | 80.0 | 141.0 |
| 4 | 73.0 | 78.0 | 147.0 |
| Mean | 69.8 | 91.6 | 183.4 |

GEAR-based averaged 2.91 hops and 1.0 mJ per delivery against 2.25 hops and 0.7 mJ for MTE, with a Jain energy index of 0.63 against 0.33. It spends more energy per packet but spreads relay load, which delays the first death. No run recorded `no_route` drops. The closing revision passed all 102 tests.

The Sprint 5 comparison used instantaneous energy at `0c5af65`. Later revisions use HELLO. Run the following Bash block from the repository root after `make setup` to reproduce the five-seed comparison in a temporary directory.

```bash
(
    set -eo pipefail
    project_python="$PWD/.venv/bin/python"
    saved="$PWD/results"
    replay_dir=$(mktemp -d)
    git archive 0c5af65 src configs | tar -x -C "$replay_dir"
    cd "$replay_dir"
    for seed in 0 1 2 3 4; do
        for protocol in shortest_hop mte gear_lite; do
            file="sprint5_${protocol}_seed$seed.csv"
            "$project_python" -m src.run --config configs/base.yaml --protocol "$protocol" --seed "$seed" --output "$file"
            cmp "$file" "$saved/$file"
        done
    done
    printf 'All 15 CSVs match. Copies are in %s\n' "$replay_dir"
)
```

### S6 (D11-12): HELLO, trial runs, tune and freeze

Tasks
- HELLO: every H rounds each sensor broadcasts an E_res snapshot; receivers update `e_est` on completion (roughly H rounds stale, plus queueing); energy goes to `ctrl`.
- Trial: 5 to 10 seeds x 4 protocols x default scenario. Sanity table: PDR plausible, FND differs by protocol, AODV overhead same order as the estimate in 4.7.
- Coarse alpha sweep (0, 0.25, 0.5, 0.75, 1) on 5 seeds to choose the range worth a fine sweep.
- Fix `theta`, `PENALTY`, `H`, `TTL` and write them to `base.yaml`.
- Fix bugs found, then **freeze protocol code**: from here bug fixes only, no logic changes.

Deliverable: trial results table, tuned parameter list.
Done when: no unexplained numbers remain (cross-check against section 11 table).

**Implementation.** HELLO follows the per-receiver estimates and completion rules in 5.4. At a round boundary the existing engine has already requested source-data radios, so HELLO joins the FIFO behind that source data. Snapshots are taken at packet creation, before the queue wait or any debit for that round. A completed control transmission returns its actual receivers to the protocol; the network helpers remain the only energy-debit and death-recording path. AODV gained a per-source discovery counter for diagnostics without changing route selection.

**Experiment design.** All measurements below are arithmetic means over shared seeds 0–4, N = 100, centered sink, R = 25 m, T = 5 s, E0 = 0.5 J. Each comparison set first measures every configuration's own FND, then rebuilds every configuration with the same seed and calls `simulate(..., until_s=cutoff)` at the earliest FND in that set. The cutoff vector in all four stages is `[310.032, 385.048, 340.096, 345.048, 345.048]` seconds. FND in tables comes from the lifetime pass; every other metric comes from the common-window pass, including energy per delivered packet. Pending packets remain in the PDR denominator.

| Protocol | Own FND (s) | Own FND (rounds) | Common PDR | Delay (ms) | Mean hops | Energy/delivery (mJ) | Total energy (J) | Control energy (J) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Shortest-hop | 349.0640 | 69.8128 | 99.1016% | 100.840 | 2.2464 | 0.7369 | 5.0312 | 0 |
| MTE | 458.0800 | 91.6160 | 99.2418% | 74.740 | 2.2465 | 0.7340 | 5.0186 | 0 |
| AODV | 428.0416 | 85.6083 | 98.8498% | 76.783 | 2.2494 | 1.1823 | 8.0636 | 3.0161 |
| GEAR-based, alpha = 0.25, H = 5 | 1000.3968 | 200.0794 | 98.9818% | 119.301 | 2.6172 | 0.9003 | 6.1378 | 0.07036 |

**Coarse alpha sweeps.** H = 10 first, then H = 5 after tuning; theta = 0.2, penalty = 0.2, TTL = 20 in both. All five alpha levels satisfy the PDR rule in each sweep. The best baseline mean PDR is MTE's 99.2418%, so the eligibility threshold is 98.2418%. Alpha = 0.25 maximizes eligible mean FND in both sweeps. Its final PDR is 0.2600 percentage points below MTE; longer lifetime comes with higher delay and energy per delivery. Alpha = 0 takes long paths (4.94 mean hops at H = 5), explaining its particularly high delay and energy.

| Alpha | FND, H = 10 (s) | PDR, H = 10 | Delay, H = 10 (ms) | FND, H = 5 (s) | PDR, H = 5 | Delay, H = 5 (ms) | Energy/delivery, H = 5 (mJ) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 783.5216 | 98.9230% | 257.624 | 954.1728 | 98.9399% | 236.535 | 1.8447 |
| 0.25 | 885.2432 | 99.0084% | 126.405 | 1000.3968 | 98.9818% | 119.301 | 0.9003 |
| 0.5 | 773.1441 | 99.1618% | 85.990 | 908.1632 | 99.1593% | 81.781 | 0.7753 |
| 0.75 | 794.0544 | 99.2259% | 80.137 | 813.1249 | 99.2600% | 78.499 | 0.7565 |
| 1 | 687.2017 | 99.2204% | 83.930 | 704.1665 | 99.2204% | 83.921 | 0.7515 |

**One-factor trials.** Reference: alpha = 0.25, H = 10, theta = 0.2, penalty = 0.2, TTL = 20. The reference appears once, shared by all four factor sweeps; every other GEAR variant changes exactly one parameter. Baselines are included in the same comparison set.

| Factor | Levels, in order | Mean own FND (s), in order | Decision |
|---|---|---|---|
| H | 5 / 10 / 20 | 1000.3968 / 885.2432 / 660.4160 | Choose 5: fresher information improves lifetime despite more overhead. |
| theta | 0.1 / 0.2 / 0.3 | 885.2432 / 885.2432 / 883.1728 | Keep 0.2; 0.1 gives no gain and 0.3 slightly reduces FND. |
| PENALTY | 0.1 / 0.2 / 0.4 | 885.2432 / 885.2432 / 885.2432 | Keep 0.2; no measured improvement in these seeds. |
| TTL | 15 / 20 / 25 | 885.2592 / 885.2432 / 885.2432 | Keep 20; 15 produces 28 TTL drops at seed 3 before own FND. |

At H = 5 / 10 / 20, common-window PDR is 98.9818% / 99.0084% / 98.9862%, delay is 119.301 / 126.405 / 135.673 ms, energy per delivery is 0.9003 / 0.8748 / 0.8441 mJ, and control energy is 0.07036 / 0.03303 / 0.01600 J. The other factor variants have identical common-window metrics to the reference; their differences appear later in the lifetime pass. TTL = 15's 0.016 s increase in mean FND accompanies drops beyond the shared cutoff and does not justify reducing TTL. Keep the 64-bit HELLO validated by hand: at R = 25 m and 250 kbps it lasts 0.256 ms, costs 3.6 uJ TX and 3.2 uJ for each sensor RX. The [final HELLO trial](results/sprint6_trial.csv) at `2fcd92b` gives 1000.3968 s FND, 98.9818% PDR and 119.301 ms delay for the selected configuration.

**AODV audit and PDR interpretation.** At own FND, every seed has exactly two discoveries per source, 200 discoveries and 20,000 RREQ broadcasts. The constant 300 s cache timeout causes the second discovery around the next source round at 310 s, before any death. The exact initial-topology cost of one RREQ flood is 15.5184–17.2464 mJ; one discovery for each of 100 sources costs 1.55184–1.72464 J of RREQ energy. Two rounds plus RREP give 3.1090–3.4547 J control energy at own FND (mean 3.20546 J). That is 6.22–6.91% of the initial 50 J, consistent in scale with 4.7's approximate 4% for one discovery round. It is 31.5–36.1% of energy consumed before FND, a different denominator. The common-window mean is lower, 3.01606 J, because seed 0's second floods are unfinished at its cutoff (13,981 broadcasts rather than 20,000).

A diagnostic subclass that only observed `forwarding_hop` found all 25 / 13 / 16 / 22 / 31 AODV `no_route` drops in seeds 0–4 occurred when the fixed route cache expired while packets were already at relays around t = 305 s. For example, seed 0 source 41 reached relay 14 at 305.08 s after its route expired at 305.076032 s. This is an observed limitation of the current fixed-timeout AODV; active routes are not refreshed. The diagnostic did not change protocol behavior. In the final common-window comparison, GEAR has no `hole`, `ttl`, `dead` or `no_route` drops: its PDR deficit consists of pending packets. Shortest-hop has 9 `dead` drops, MTE none, and AODV 2 `dead` plus the 107 expiry drops. The ideal channel therefore does not imply PDR = 1 when stopping with queued packets.

**Artifacts and reproduction.** The runner records effective configuration JSON, seed, stage, lifetime/common-window pass, cutoff, observed FND, own lifetime FND, generated/delivered/pending counts, all drop reasons, data/control/total energy, energy per delivery, ledger-balance error and AODV counters. Undefined FND in a common-window run remains blank; it is not replaced by the cutoff. The four CSVs contain 80 + 120 + 80 + 40 = 320 measurement runs (160 lifetime and 160 common-window runs), separate from Sprint 5. The commands write new CSVs to `reproduced/` and preserve the historical files. The `initial` and `tune` stages explicitly construct the H = 10 reference even though `base.yaml` is now H = 5. Delay is now computed by subtracting exact event times before conversion to seconds. The last decimal places can therefore differ from the archive.

```sh
python -m src.sprint6 --stage initial --output reproduced/sprint6_initial.csv
python -m src.sprint6 --stage tune --alpha 0.25 --output reproduced/sprint6_tuning.csv
python -m src.sprint6 --stage resweep --hello 5 --output reproduced/sprint6_alpha_h5.csv
python -m src.sprint6 --stage final --alpha 0.25 --hello 5 --output reproduced/sprint6_trial.csv
```

The final defaults are written to `configs/base.yaml`. Protocol behavior is frozen after the Sprint 6 acceptance checks; subsequent changes are bug fixes only. Five seeds establish a trial trend, not statistical significance. Sprint 7 covers the 30-seed paired analysis with 95% confidence intervals and the alpha grid in steps of 0.1.

**Acceptance at `2fcd92b`.** The final targeted command in README passed 102 tests. `make check PYTHON=.venv/bin/python` passed all 123 tests with no broken dependencies, and `git diff --check` passed. Verification of all 320 CSV rows confirmed shared seeded topologies, own-FND/common-window pairing, packet-count identities and energy conservation (maximum absolute ledger error 3.35e-11 J). Across stages, 120 repeated measurements matched exactly; the runner's test also checks byte-for-byte CSV reproducibility. No failing or flaky tests were observed. Format/lint/typecheck/build are unavailable (N/A); integration/end-to-end/performance test expansion remains with CI by the repository's test-tier policy. Sprint 6 is complete.

### S7 (D13-14): Bulk runs, plots, significance

Tasks
- Generate the default and one-factor-at-a-time scenarios (N, sink, T, E0) for 840 lifetime runs and the alpha sweep for 330 GEAR-based lifetime runs. Collect PDR and delay with the shared cutoff from section 7.4.
- Run with `multiprocessing.Pool`; write one CSV row per run so an interrupted batch can resume.
- `plots.py`: bar charts with 95% CI for PDR, delay, energy per packet and FND versus N and T; alpha-sweep curves; residual-energy heat map.
- Compare GEAR-based with each baseline using paired FND differences. Highlight the strongest observed baseline and report the Wilcoxon sensitivity result for skewed differences.

Deliverable: complete CSVs (30 seeds) and the figure set.
Done when: every metric has a figure; every figure states seeds and confidence level.

**Sprint 7 measurement and analysis rules.** The main comparison uses the frozen Sprint 6
configuration (alpha 0.25, H = 5) and seeds 100–129. Each seed runs the default and six
one-factor changes covering N = 50 or 200, outside sink at (110, 50) m, T = 1 or 10 s, and
E0 = 2 J. The secondary alpha sweep uses eleven levels on the default topology. Each
main group uses the earliest exact FND among its four protocols. Each sweep group uses
the earliest among its eleven GEAR settings and three baselines. The sweep references
the same three baseline lifetimes already measured for the default scenario. There
are 1,170 lifetime and 1,260 common-window logical rows.

Every completed over-the-air TX counts once towards data or control bits, including
the last TX at FND. Every common-window snapshot for the default scenario records
sensor coordinates and residual joules. Heat-map cells use a 5 × 5 grid. Within each
cell, each contributing seed receives equal weight.

Statistical summaries weight seeds equally and record contributing counts and two-sided
95% Student-t intervals. Pair GEAR with each baseline by seed, report all 21 contrasts
and apply Holm correction to their primary two-sided p-values. Report the exact sign
test for constant nonzero differences and p = 1 for all ties. Absolute sample skewness
above 1 triggers the additional Wilcoxon signed-rank sensitivity test. Select the sweep
alpha by maximum mean own FND among levels within one percentage point of the best
sweep baseline PDR. Break exact ties by higher mean PDR, then lower alpha.

**Acceptance at `fc59e67`.** All 210 scenario/seed groups produced 2,430 measurements and 12,000 sensor observations. Verification checked each exact cutoff, paired topology, packet counts, energy ledger, 21 paired contrasts, 11 alpha levels and nine figures. The largest absolute energy discrepancy was 8.72e-11 J, below the 1e-9 J limit. The full suite passed 154 tests. A clean serial replay of the 2 J scenario for seed 118 matched its eight parallel measurements byte for byte. Replaying the historical five-seed Sprint 6 trial reproduced all 40 rows byte for byte.

The full simulation and analysis took 27 min 55 s in this environment with ten workers. The original checkpoint replay matched all 18 files in that directory. A [fresh review](SPRINT_REVIEW.md) found that a different filesystem order changed key order in the analysis manifest. Sprint 8 sorts these filenames. Main-comparison GEAR outlasted MTE by a mean 669.9 s in the default scenario (paired 95% CI 579.6 to 760.2 s). The separate sensitivity analysis selected alpha 0.1. [Full report](REPORT.md) · [Data, summaries and manifests](results/sprint7/README.md) · [Figures](figures/sprint7/)

### S8 (D15-16): Report and defense

Tasks
- Write the report using the structure in 12.1; insert figures and tables from S7. Draft intro and protocol sections while S7 runs.
- Write the **Limitations** section (11.3) and the list of AODV simplifications.
- Slides: problem, four protocols, key results, limitations.
- Rehearse the questions in 12.2.
- Re-run everything from scratch with one command to confirm reproducibility; update README.

Deliverable: report, slides, reproducible repo.
Done when: the final checklist in section 13 passes.

**Acceptance.** The [single command](README.md#tái-lập-toàn-bộ-thực-nghiệm-bằng-một-lệnh) ran in a clean Linux checkout with Python 3.13.7 and an empty checkpoint directory. All 170 tests and the dependency check passed. The 320 trial rows and 2,430 production rows matched the published measurements apart from the documented rounding of delays. Sprint 7 run IDs reflect the updated engine. All nine charts matched the archive, and a serial replay from checkpoints reproduced all 18 Sprint 7 files byte for byte. The [review](SPRINT_REVIEW.md#verification-after-corrections) includes the numerical checks.

The [16-page report](REPORT.pdf) includes the four hypotheses and all nine charts. The [ten-slide presentation](slides.pptx) includes the Vietnamese script in its speaker notes. The [mock defense](DEFENSE.md) covers the nine questions in section 12.2 and four follow-ups. A synthetic Vietnamese reading took about 6 min 42 s with transitions. Live timing depends on the presenter.

### Future extension — Local results dashboard

After the eight sprints, consider a local browser dashboard launched with `make dashboard`. Users could select a protocol, seed, and scenario, then run the existing simulator and view packet delivery ratio, mean delay, mean hop count, time to first node death, and energy use in a table. Show control energy separately and keep the results available as CSV.

### Risk handling

- **S5 slips:** take time from S6 (fewer trial seeds). Never cut tests from S1 to S3.
- **Need 3 weeks instead of about 2.3:** add one buffer day after S5 and one after S7.
- **Short on time, cut in this order:** residual-energy heat map, PDR-vs-time plot, then keep AODV at its minimal simplified form. Do not run the full factorial (4320); keep one-factor-at-a-time (840).

---

## 10. Pitfalls

| Pitfall | Symptom | Prevention |
|---|---|---|
| Forgetting E_Rx in hop cost | Energy too low, MTE picks many short hops | Weight = E_Tx + E_Rx; two-node test |
| Mixed units (nJ, uJ, J) | Lifetime off by orders of magnitude | SI units everywhere, convert only at the edge |
| Dead nodes still receive or forward | PDR too high after FND | Protocols filter `alive`; engine rechecks |
| Loops at holes | Packets circulate until TTL | `visited` plus TTL; count drops by reason |
| Disconnected topology | PDR < 1 from the start | Check connectivity, regenerate |
| Different tie-breaks per protocol | Small differences hard to explain | One shared tie-break rule |
| PDR measured after FND | Early-collapsing protocol penalized unfairly | Fixed window [0, FND] |
| One RNG for topology and protocol | Same seed, different topology across protocols | Separate RNG streams |
| Broadcast Rx miscounted | Control energy too low or too high | Every neighbor in R pays E_Rx once |
| Stale AODV routes | Packets sent to dead nodes | Delete routes in `on_node_death` |
| Charts without error bars | Cannot tell if differences are real | Always 95% CI and seed count |

---

## 11. Expected results and interpretation

### 11.1 How to read surprises

| Observation | Possible meaning | Check |
|---|---|---|
| MTE almost equals shortest-hop | All hops shorter than the optimum hop length (4.3) | Try larger R or smaller E_elec |
| GEAR-based worse than shortest-hop at every alpha | Hole handling bug, stale HELLO, or poor alpha/theta | Count hole/TTL drops; try instantaneous energy to rule out staleness |
| Low PDR for all protocols | Disconnected topology or TTL too small | Check connectivity, raise TTL |
| AODV energy unusually high | Routes deleted too often, or broadcast Rx miscounted | Print discoveries per source |
| FND improves but delay jumps | Detours or queues piling on a few nodes | Look at mean hops and queue lengths |

### 11.2 Expected AODV overhead

About 4% of initial network energy for one discovery per source (4.7), growing after nodes start dying. Use as a sanity band, not as a target.

### 11.3 Threats to validity (put in the report)

- Ideal MAC and channel; real hardware has collisions, loss and overhearing.
- Static topology; sink without an energy limit.
- Energy parameters come from the LEACH literature; other hardware changes the ratios (and the optimum in 4.3).
- FND is sensitive to a single node, so confidence intervals can be wide.
- AODV is simplified and does not represent every real implementation.

---

## 12. Report and defense

### 12.1 Report structure

1. Introduction: WSN, the problem, the energy hole, contributions.
2. Theory: energy model, optimal hop count, lifetime.
3. Protocols: baselines and the proposed one, with pseudocode.
4. Simulation: architecture, assumptions, validation tests.
5. Experiment design: scenarios, seeds, statistics.
6. Results and discussion: one chart per metric, alpha sweep, interpretation.
7. Limitations and future work: section 11.3, LEACH multi-hop, GPSR, real MAC.
8. Conclusion.
9. References.

### 12.2 Likely questions and short answers

| Question | Answer direction |
|---|---|
| Why base on GEAR? | The assignment gives the sink position; distance plus residual energy targets the energy hole; GEAR was also compared against GPSR in its own paper. |
| Why not ARPEES? | The assignment allows it only with clear, verifiable documentation; none was found, so it was not used. |
| Why FND? | Required by the assignment; sensitive to the weakest node, which exposes the hole. HND added as a supplement. |
| Where does the energy model come from? | First-order radio model from LEACH; reference parameters from that paper; other hardware changes the parameters. |
| Why is MTE close to shortest-hop? | Electronics dominate at R = 25 m (4.3). Equal hop counts can still have different total radio costs and relay loads. |
| How does your AODV differ from the standard? | List in 5.3; RREQ and RREP energy is still fully counted. |
| Is it statistically meaningful? | 30 seeds, 95% CI, paired tests on shared topologies. |
| Can a self-written simulator be trusted? | Validation tests in 7.6: hand-computed energy, conservation, reproducibility, PDR = 1 with infinite energy. |
| How would you extend it? | LEACH multi-hop, GPSR, a collision-aware MAC, mobility, hardware-specific parameters. |

---

## 13. Final checklist

- [x] Four protocols run on the same topology, seed and energy model.
- [x] All tests in 7.6 pass and energy conservation is demonstrated.
- [x] Every main configuration has 30 seeds and every chart labels its 95% CI and seed count.
- [x] The full alpha curve and the selection rule are reported.
- [x] AODV simplifications and channel/MAC assumptions are listed in the report.
- [x] The report explains the decision on ARPEES.
- [x] Sources cited in the report are verified.
- [x] The README includes [one command to reproduce the experiments](README.md#tái-lập-toàn-bộ-thực-nghiệm-bằng-một-lệnh).

---

## 14. References

The report uses three verified references.

- Heinzelman, Chandrakasan and Balakrishnan (2002). [An Application-Specific Protocol Architecture for Wireless Microsensor Networks](https://users.eecs.northwestern.edu/~peters/references/LeachHeinzelman02.pdf), p. 665, Fig. 5.
- Yu, Govindan and Estrin (2001). [Geographical and Energy Aware Routing](https://ics.uci.edu/~dsm/ics280sensor/readings/networks/Estrin_geo-routing01.pdf), sections 3.1 and 3.2.
- Perkins, Belding-Royer and Das (2003). [Ad hoc On-Demand Distance Vector (AODV) Routing, RFC 3561](https://datatracker.ietf.org/doc/html/rfc3561), sections 5 and 6.

Additional research links

- Heinzelman, Chandrakasan, Balakrishnan. *Energy-Efficient Communication Protocol for Wireless Microsensor Networks* (LEACH, HICSS 2000). https://ieeexplore.ieee.org/document/926982
- Heinzelman, Chandrakasan, Balakrishnan. *An application-specific protocol architecture for wireless microsensor networks*, IEEE Trans. Wireless Commun., 2002. https://ieeexplore.ieee.org/document/1045297
- LEACH paper (PDF): https://www.cs.montana.edu/courses/csci566/HW/HW2/LEACH.pdf
- Heinzelman thesis (MIT), detailed radio model: https://dspace.mit.edu/handle/1721.1/26881
- Yu, Govindan, Estrin. GEAR, UCLA technical report, 2001. https://userpages.cs.umbc.edu/younis/Sensor_Networks/Reading_Assignments/14.pdf
- Lindsey, Raghavendra, Sivalingam. *Data gathering algorithms in sensor networks using energy metrics* (PEGASIS), IEEE TPDS, 2002. https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_journals_992869907
- Surveys: https://arxiv.org/pdf/1404.1464, https://arxiv.org/pdf/1210.2940, https://arxiv.org/pdf/1005.4013

Verify the following reading suggestions before citing them.

- RPL, RFC 6550.
- Younis, Fahmy. *HEED: A Hybrid, Energy-Efficient, Distributed Clustering Approach for Ad Hoc Sensor Networks*, 2004.
- Karp, Kung. *GPSR: Greedy Perimeter Stateless Routing for Wireless Networks*, MobiCom 2000.
- Intanagonwiwat et al. *Directed Diffusion*, MobiCom 2000.
- Heinzelman, Kulik, Balakrishnan. *Adaptive Protocols for Information Dissemination in Wireless Sensor Networks* (SPIN), 1999.

---

## 15. Glossary

| Term | Meaning |
|---|---|
| Sink | Collection point for all data |
| Hop | One transmission between two neighboring nodes |
| Next hop | Neighbor chosen to forward a packet |
| R | Transmission range |
| PDR | Packet delivery ratio |
| FND / HND | First node dies / half of the nodes dead |
| Convergecast | All nodes send to one sink |
| Energy hole | Region near the sink that drains early from forwarding load |
| Learned cost | Penalty added after a dead end (GEAR idea) |
| Control overhead | Energy or bits spent on non-data messages |
| Seed | Random generator initial value for reproducibility |
