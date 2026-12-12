# Review of WSN Sprints 1–7

Reviewed revision `fc59e67` on Linux with Python 3.13.7 and the project's pinned dependencies. The headline result holds for the frozen experiment. On the 30 default seeds, GEAR's mean time to first node death was 1,127.3 s versus 457.4 s for MTE. The paired difference was **669.9 s**, with a 95% interval of **579.6–760.2 s**. GEAR delivered 99.13% of generated packets over the common window, versus 99.29% for MTE, and its mean delay was 96.8 ms versus 73.3 ms.

**Verdicts at `fc59e67`.** Sprints 1, 2 and 5 passed review. Sprints 3, 4, 6 and 7 had reproducible defects detailed below. All seven historical test suites passed.

**After corrections.** All nine findings are resolved. The [Sprint 8 review](#sprint-8-corrections) records the changes and [verification results](#verification-after-corrections). The clean replay reproduced the published conclusions. GEAR's handling of a packet that exhausts its neighbors remains a documented model limitation.

## Findings

### Medium severity

1. **A packet on an old AODV path can evict its source's valid replacement route.** At a relay, forwarding looks up the *current* route by source. If the relay is absent from that route, it deletes the cache entry for every later packet from the source. With seed 0, nine sensors in a 3 × 3 m area, sink at (3, 1.5), range 1.35 m, 2 J, a 25 ms generation interval and a 60 ms route timeout, relay 6 tried to forward source 1's 75 ms packet at 202.408 ms. It deleted the live path 1 → 2 → 5 → 9, valid until 229.256 ms. There were 17 such evictions by 1.5 s. In a diagnostic run that retained the valid cache entry, discoveries fell from 150 to 139 and control energy from 0.08938 J to 0.08299 J. An observer replayed all 210 published AODV lifetime runs, matched their death times and delivery counts, and recorded zero such evictions. The documented drops when a route expires in flight have a different cause. Drop the off-path packet without evicting a usable replacement. [AODV forwarding](src/protocols/aodv.py#L243)

2. **Reusing a Sprint 7 output directory can present a previous experiment's report and figures alongside new measurements.** Run a default-only batch, then an outside-only batch into the same custom directory. Both complete successfully. The directory still contains the earlier default README and five obsolete figures, including the alpha sweep and residual-energy map. The new manifest omits them, but opening the README presents old numbers and links to the new CSVs. Publish a consistent set of generated files when the scenario set changes. [Analysis publication](src/sprint7_analysis.py#L193)

3. **The Sprint 6 experiment runner accepts negative batteries and publishes negative energy.** Starting from the base YAML, set two sensors, area [1, 1], sink [0, 0] and `e0_joule: -0.01`. Run `src.sprint6 --stage final --seeds 0`. The AODV common-window row records **−0.02 J** of control energy and passes the ledger check. The single-run CLI validates battery capacity, but the shared loader and batch path allow the invalid input through. Validate capacity at the common experiment entry point before building nodes. [Configuration validation](src/config.py#L48) - [Energy debit](src/network.py#L111)

4. **Repeated Sprint 6 seed arguments silently weight a topology multiple times.** Running the final stage with `--seeds 0 0 1` produced 24 rows with only 16 distinct run IDs. Seed 0 contributes twice to the tuning means. Reject duplicate seeds before measuring, as the Sprint 7 runner already does. The published trials use five distinct seeds. [Sprint 6 comparison](src/sprint6.py#L131)

### Lower severity

5. **Sprint 7's analysis manifest depends on filesystem directory order.** Regenerating from the published CSVs on the same interpreter produced identical tables, figures and checksums. The manifest's bytes differed because the table and figure keys were serialized in a different order. Its parsed JSON was equal. Sort the staged filenames before constructing the manifest to make the byte-level reproduction claim portable. [Manifest construction](src/sprint7_analysis.py#L232)

6. **Delivery delay can round a completed transmission down to zero.** With one sensor, a 1 s interval, a two-bit packet, bitrate of 10¹⁸ bit/s and a battery of 10⁻⁸ J, the exact clock records a delivery and death at 1 + 2 × 10⁻¹⁸ s. The recorded mean delay is 0 s. Generation and arrival are each converted to float before subtraction. Subtract exact timestamps first and convert the duration at the reporting boundary. The project already tests this range of timestamp precision for cutoffs. [Generation](src/run.py#L208) - [Delivery](src/run.py#L95) - [Delay measurement](src/metrics.py#L48)

7. **The one-flood AODV energy diagnostic overcounts on topologies joined only through the sink.** With seed 7, two sensors in a 50 × 50 m area, sink at (25, 25) and range 25 m, each sensor can reach only the sink. Each discovery sends one 192-bit RREQ costing 10.8 µJ. The reported `aodv_one_flood_j` is 21.6 µJ, the sum for both independent floods. The actual control ledger charges both correctly. Compute the diagnostic per source-reachable sensor component, or label it as an all-sensors reference. The sensor-only graphs were connected throughout the 30-seed production matrix. [Flood diagnostic](src/sprint6.py#L103)

8. **Malformed AODV control sizes silently change the experiment.** Set `rreq_bits: 192.9` and `rrep_bits: true` in the AODV YAML section. The single-run CLI succeeds and reports 192 and 1 bit respectively. Converting with `int()` before validation defeats the positive-integer check and changes control airtime and energy. Validate the raw YAML values. [AODV configuration](src/protocols/aodv.py#L53)

9. **The Sprint 4 reproduction commands overwrite historical CSVs with today's settings.** At HEAD, each seed-7 command changes the run ID, configuration JSON and least-significant digits of energy. The reported FND, PDR and delay still agree. All three historical files reproduce exactly from `c39f7fa`. Point the instructions at that revision and a separate output directory. [Sprint 4 commands](plan.md#s4-d7-8-mte-and-aodv)

## GEAR model limitation observed in a published run

In the outside-sink scenario at seed 108, sensor 30 tried to forward a packet from source 22 at 75.272256 s having already visited all 11 of its neighbors. Dropping *that packet* as a hole was consistent with the loop rule. The implementation also assigned sensor 30 infinite learned cost for all future packets, although a live path 30 → 14 → 43 → 87 → 12 → 100 still existed. Another source's packet at sensor 63 immediately changed its next hop from 30 to 22 when the mark was present.

This follows the documented Sprint 5 heuristic. A hole count can therefore describe exhaustion of one packet's unvisited neighbors on a connected network. As a sensitivity check on this seed only, retaining a finite penalty for that multi-neighbor relay changed GEAR's own FND from 166.168 s to 166.184 s. Both runs delivered 1,822 packets at the published 95.48 s common cutoff. [GEAR next-hop selection](src/protocols/gear_lite.py#L78) - [Protocol specification](plan.md#54-gear-based-self-proposed)

## Sprint verdicts

The verdict covers the sprint's promised behavior, including supported inputs. Each row also identifies which acceptance checks passed on the assignment configuration.

| Sprint | Verdict | Evidence |
|---|---|---|
| 1 - Radio and configuration | **Pass** | The CLI printed 236 µJ TX at 30 m, 507.692 µJ at the 87.706 m crossover, and 720 µJ at 100 m. Reference RX was 200 µJ. Doubling the electronics coefficient through YAML produced the hand-calculated 1.708 mJ ledger on a two-link chain. Missing fields named the file and key. Finding 3 concerns the experiment runner's battery inputs. |
| 2 - Topology | **Pass** | All 300 networks were connected, using seeds 0–99 at each size. Mean sensor degrees were 7.6468, 15.5298 and 31.0591 at 50, 100 and 200 nodes. Radius equality, outside sink, 100-attempt exhaustion and independent topology/traffic streams passed. |
| 3 - Event engine and shortest-hop | **Fail** | A supported exact-timing case records zero delay (finding 6). The normal four-hop path took 64 ms, and two packets waiting behind a relay's own transmission reached the sink in FIFO order at 32 and 48 ms. All four protocols delivered 4/4 packets in a drained, unlimited-energy chain. Cutoff, TTL, simultaneous death and energy tests passed. |
| 4 - MTE and AODV | **Fail** | AODV evicted a valid route under congestion (finding 1). Independently computed minimum-energy paths agreed for all 100 sources on seed 7. Shortest-hop and MTE used the same hop counts and differed on 40 paths. Node 21 relayed for 26 sources versus 14. All three baseline CSVs reproduced at the closing revision. |
| 5 - GEAR core | **Pass** | All 15 five-seed comparison files and the additional GEAR seed-7 file reproduced byte for byte at `0c5af65`. Mean FND was 183.42 rounds for GEAR, 91.62 for MTE and 69.81 for shortest-hop. Greedy progress, threshold ties, detours, simple paths, TTL and named drops passed. A trace of all 91,700 generated packets found zero repeated nodes. It counted 91,367 deliveries, 327 pending, four dead-node drops and two TTL drops. |
| 6 - HELLO and tuning | **Fail** | The custom experiment inputs in findings 3 and 4 produce invalid measurements or seed weighting. On the frozen trials the five-seed rule selected α = 0.25 at both HELLO intervals, and H = 5 gave 1,000.3968 s mean FND. The one-factor trials retained the 0.2 energy threshold, 0.2 penalty and 20-hop TTL. A 64-bit HELLO took 0.256 ms, costing 3.6 µJ TX and 3.2 µJ per sensor RX. Tests verified creation-time snapshots, updates on completed receptions, and unfinished broadcasts at cutoff. Git showed zero changes under `src/protocols/` between the freeze and Sprint 7. |
| 7 - Experiments and report | **Fail** | Stale publication and noncanonical manifest ordering affect reproducibility (findings 2 and 5). The 30-seed data passed independent checks of all 210 scenario/seed groups, 2,430 measurements, 12,000 sensor observations and 100 heat-map cells. All nine figures specify seed counts and confidence level. The published numerical conclusions reproduced. |

## Reproducibility details

- **Radio model.** The original plan inferred a general optimum from two integer hop counts. The [corrected calculation](plan.md#43-optimal-hop-count-analysis) separates those examples from the continuous minimum at 87.7 m and applies the actual 25 m range. An independent sweep at 1 mm increments agreed with the minimum. A single packet over a 100 m chain cost 1.50 mJ for four hops and 1.88 mJ for five hops in the simulator ledger.
- **Example configuration.** In the original plan PyYAML parsed `50e-9` and `10e-12` as strings. Loading that example failed at `radio.e_elec`. The [updated YAML](plan.md#83-sample-config) passes the scenario loader and exactly matches [the frozen base configuration](configs/base.yaml).
- **Historical Sprint 3.** Two new runs at `2d00ec6` produced identical bytes and FND of 230.064 s. Against the CSV stored at that exact revision, the only differing field was `jain_energy`, 0.19287999226581842 versus 0.19287999226581823. A left-to-right sum of the same sensor expenditures reproduces the archived value exactly. The artifact does not identify the summation/runtime that wrote it. Sprint 4 refreshed this CSV, and its version reproduced byte for byte.
- **Sprint 5 provenance.** The closing revision collected 102 passing tests. The 82 in the sprint narrative predates the final test additions. The Sprint 6 documentation also cites a HELLO-enabled trial at `0c5af65`. That tree contains instantaneous-energy GEAR and no Sprint 6 runner. The archived Sprint 6 trials are the reproducible source for the quoted tuned values. [Sprint 5 acceptance](plan.md#s5-d9-10-gear-based-core-highest-risk) - [Sprint 6 reference](README.md#kết-quả-và-cách-tái-lập-sprint-6)
- **Independent numerical checks.** From raw measurements, reconstructed exact rational common cutoffs and matched topology identifiers within each comparison, accounted for generated, delivered, pending and dropped packets, and checked energy per delivery. Rebuilding each Sprint 6 configuration from its recorded seed yielded one topology per seed across all 320 rows. The 120 repeated effective measurements matched. The maximum absolute ledger discrepancy was 8.72 × 10⁻¹¹ J in Sprint 7 and 3.35 × 10⁻¹¹ J in Sprint 6, within the 10⁻⁹ J limit.
- **Statistics and presentation.** Independently recomputed 1,863 summary rows, all 21 paired tests and Holm-adjusted p-values, three triggered Wilcoxon checks, the 11-level alpha selection and the spatial means and intervals with equal weight per contributing seed. All 11 alpha levels cleared the 98.290% PDR threshold. The sweep selected α = 0.1. All 205 rounded numeric entries in the four main results tables agreed. The 840 main lifetime rows recorded zero observed HND values because the runs stopped at FND.
- **Sprint 6 replay.** The four canonical runs produced 80 initial, 120 tuning, 80 resweep and 40 final rows. All four CSVs matched the published files byte for byte.
- **Sprint 7 replay.** The full batch started with an empty checkpoint directory. The initial terminal session reported status 143 after logging 32 groups, without a Python traceback. The production resume command completed all 210 groups using only checkpoints created during this review. Seventeen of 18 files matched byte for byte, including the raw measurements, sensor observations, all derived tables, the results README, measurement manifest and nine PNGs. Only the order of filenames inside the `tables` and `figures` dictionaries in `analysis_manifest.json` differed. Every stored hash and value agreed.

## Commands and verification

The main verification commands ran from the repository root.

```sh
make check PYTHON=.venv/bin/python
.venv/bin/python -m src.radio
.venv/bin/python -m src.sprint7 all --workers 10 --output-dir "$review_dir/s7"
.venv/bin/python -m src.sprint6 --stage initial --output "$review_dir/s6-initial.csv"
.venv/bin/python -m src.sprint6 --stage tune --alpha 0.25 --output "$review_dir/s6-tune.csv"
.venv/bin/python -m src.sprint6 --stage resweep --hello 5 --output "$review_dir/s6-resweep.csv"
.venv/bin/python -m src.sprint6 --stage final --alpha 0.25 --hello 5 --output "$review_dir/s6-final.csv"
```

Here `review_dir` is a fresh temporary directory, created with `mktemp -d`. Historical snapshots came from `git archive`. Each snapshot ran its own tests with the project interpreter using `python -m pytest -q`. Historical CSVs came from `python -m src.run --config configs/base.yaml --protocol PROTOCOL --seed SEED --output FILE`. The Sprint 2 sample topology also reproduced with the same SHA-256 digest.

| Sprint | Tested revision | Passing tests | Failing tests |
|---|---|---:|---:|
| 1 | `5f5e912` | 16 | 0 |
| 2 | `a484d7d` | 32 | 0 |
| 3 | `2d00ec6` | 43 | 0 |
| 4 | `c39f7fa` | 78 | 0 |
| 5 | `0c5af65` | 102 | 0 |
| 6 | `2fcd92b` | 123 | 0 |
| 7 | `fc59e67` | 154 | 0 |

The counts overlap because later sprints retain earlier tests. No flaky or pre-existing pytest failures were observed. The dependency check passed. Formatting, lint, typecheck and a separate build command are unavailable in this repository. The historical review ran on Linux. Its conclusions apply to the simulated ideal channel and the seeds and scenarios listed in the experiment manifest.

## Sprint 8 corrections

The changes preserve the frozen GEAR heuristic. The [report](REPORT.md#7-giới-hạn-và-hướng-tiếp-theo) explains its limitation, including the verified path from node 30 on seed 108. The [defense notes](DEFENSE.md) use the same trace to distinguish a packet that cannot revisit a neighbor from a partitioned network.

| Finding | Change | Verification |
|---|---|---|
| 1 - AODV cache | A packet at a relay outside the replacement path is dropped. A live replacement route stays usable. | The nine-sensor stress case fell from 150 to 139 discoveries over 1.5 s. Control use fell from 0.08938 J to 0.08299 J. A separate regression checks the next packet from the source. |
| 2 - Output reuse | Retire only optional, previously generated files whose checksums still match the prior analysis manifest. | A default-only run followed by an outside-only run matches a fresh outside-only publication. The single-seed CLI check also preserved an edited figure, a note and a symbolic link. A damaged prior manifest allows regeneration and prevents unverified cleanup. |
| 3–4 - Experiment inputs | Reject nonpositive, nonfinite and Boolean battery capacity, and reject duplicate Sprint 6 seeds before measuring. | Regression cases include a negative battery, zero, infinity, NaN, true and repeated seeds. The previous CSV stays intact on rejection. |
| 5 - Manifest order | Sort table and figure names before writing checksums. | Forced reverse filesystem enumeration produces sorted keys. Single-scenario charts now pass symmetric confidence half-widths to Matplotlib without array conversion warnings. |
| 6 - Delay | Subtract exact event times before converting the duration to seconds. | A packet generated at 1 s and delivered two attoseconds later retains a mean delay of 2 × 10⁻¹⁸ s. |
| 7 - RREQ reference cost | Average the cost of a complete initial flood over sources, with the sink excluded from forwarding. | Two isolated sensors each cost 10.8 µJ per discovery. With two connected sensors and one isolated sensor, the per-source mean is 30.8 µJ. |
| 8 - AODV control fields | Validate RREQ and RREP sizes before conversion, retaining the existing support for quoted whole numbers. | Fractional and Boolean sizes fail both the direct protocol and CLI checks. CLI diagnostics include the input file and field. |
| 9 - Historical commands | Export the source and configuration into fresh temporary directories with `git archive`. | The three Sprint 4 files at `c39f7fa` and all 15 five-seed Sprint 5 files at `0c5af65` matched byte for byte using the revised commands. |

The closing Sprint 5 test count is 102. The HELLO trial comes from [Sprint 6 at `2fcd92b`](results/sprint6_trial.csv). The original data under `results/` and `figures/` remain unchanged.

### What changed in the AODV stress case

The same 531 packets were generated in both runs of finding 1. A packet already queued at the wrong relay still had to be dropped. Preserving the replacement route let subsequent packets reuse it.

| Measurement at 1.5 s | Original | Corrected |
|---|---:|---:|
| Packets at relays outside a valid replacement path | 17 | 21 |
| Valid replacement routes evicted by those packets | 17 | 0 |
| Discoveries | 150 | 139 |
| Control energy (J) | 0.08938 | 0.08299 |
| Delivered / dropped for lack of route / pending | 243 / 223 / 65 | 246 / 224 / 61 |

Queue timing changed with the number of discoveries. The total number of `no_route` drops increased by one in this short run. This example verifies cache retention under congestion. The main comparison uses the frozen 300 s timeout.

### Verification after corrections

The final suite adds 16 cases and strengthens one timing assertion. Running those 17 cases against an isolated copy of `fc59e67` produced 16 expected failures, one pass and 336 warnings. The passing case protected a user's notes after damage to a manifest. All 17 passed on the corrected code with deprecation warnings treated as errors. The historical suites above used each revision's own tests.

Both the workspace and a clean Linux checkout using Python 3.13.7 passed all 170 tests and `pip check`. The clean checkout installed dependencies into an empty virtual environment from locally cached wheels. No flaky failures were observed.

```sh
make check PYTHON=.venv/bin/python
make -j2 reproduce SPRINT7_WORKERS=10
```

The [one-command workflow](README.md#tái-lập-toàn-bộ-thực-nghiệm-bằng-một-lệnh) writes into `reproduced/`. Sprint 7 run identifiers include a fingerprint of the engine. To compare revisions, match each row by family or stage, scenario where applicable, configuration, protocol, seed and measurement window. Verify the configuration JSON and exact cutoff before comparing outcomes.

| Clean replay check | Result |
|---|---|
| Sprint 6 | All 320 rows matched the archive apart from 310 mean delays that changed by at most 2.78 × 10⁻¹⁵ s. The 120 repeated measurements agreed. The selected settings remained α = 0.25 and H = 5. |
| Sprint 7 | All 210 scenario/seed groups and 240 exact common cutoffs passed. The 2,340 distinct simulations produced 2,430 rows because 90 baseline windows could be reused. All run IDs matched the updated engine. Of the measured fields, only mean delay changed, in 2,419 rows by at most 4.85 × 10⁻¹⁴ s. |
| Conservation | Every packet was delivered, pending or assigned one drop reason. Maximum absolute energy discrepancies were 3.35 × 10⁻¹¹ J in Sprint 6 and 8.72 × 10⁻¹¹ J in Sprint 7. Both were below 10⁻⁹ J. |
| Statistics | Recomputed 1,863 summaries, 21 paired comparisons with Holm adjustment, three Wilcoxon checks, 11 α levels and 100 spatial intervals. All agreed. The largest adjusted p-value was 4.86 × 10⁻⁷. The sweep still selected α = 0.1. |
| Published artifacts | All 12,000 residual readings, the spatial and paired tables, the results README and nine PNG files matched the archive byte for byte. The summary and α tables differed only in delay statistics. A single-worker replay of the new checkpoints reproduced all 18 Sprint 7 outputs byte for byte, including both manifests. |
| Recovery | A separate four-worker run started with 1,930 valid checkpoints and regenerated the missing 410. All 2,340 checkpoint files and all 22 outputs across both sprints matched the clean ten-worker run byte for byte. The comparison below also rejected a copy with one altered delivery count. |
| Presentation | Checked 205 numbers in the main report tables, 156 numbers in the PDF appendices and the pixels of all nine embedded charts. Regenerating both slide formats from the clean replay yielded identical files. All 243 editable labels matched the PDF and each of the ten slides carried its speaker notes. |

Two long-running terminal sessions reported status 143 while the simulations continued. The clean run finished in its own directory. Both the logs and the independent file checks confirmed completion. The separate recovery run of `make -j2 reproduce` returned exit code 0.

The [defense drill](DEFENSE.md) used synthetic Vietnamese speech. The main script took 375.3 seconds, or 402.3 seconds with nine 3-second transitions. The 13 questions and answers took a further 476.9 seconds. Slide checks included rendering the shape and text data locally. Native PowerPoint, a live human rehearsal and the other operating systems in CI were unavailable locally.

<details>
<summary>Check the 2,750 measurement rows and nine figures against the archive</summary>

Run this optional check from the root after `make -j2 reproduce`. It assumes the Python and package versions above. Chart bytes can also depend on fonts. The comparison allows the change in Sprint 7 run IDs and up to 10⁻¹² s of delay rounding. It checks every other measurement field exactly, including the packet counts, configuration, timing fractions and energy ledger.

```sh
.venv/bin/python - <<'PY'
import csv
from pathlib import Path

def read_rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    fields = ("stage", "family", "scenario", "configuration", "protocol", "seed", "run_kind")
    indexed = {tuple(r.get(k) for k in fields): r for r in rows}
    assert len(indexed) == len(rows) == len({r["run_id"] for r in rows}), path
    return indexed

archive, replay = Path("results"), Path("reproduced")
sizes = {"sprint6_initial.csv": 80, "sprint6_tuning.csv": 120,
         "sprint6_alpha_h5.csv": 80, "sprint6_trial.csv": 40,
         "sprint7/measurements.csv": 2430}
for name, count in sizes.items():
    old, new = read_rows(archive / name), read_rows(replay / name)
    assert len(old) == count and old.keys() == new.keys(), name
    for key, before in old.items():
        after = new[key]
        if name.startswith("sprint7/"):
            before.pop("run_id")
            after.pop("run_id")
        delta = abs(float(before.pop("delay_mean_s")) - float(after.pop("delay_mean_s")))
        assert delta <= 1e-12 and before == after, (name, key, delta)
    print(name, count, "rows matched")

figures = list(Path("figures/sprint7").glob("*.png"))
assert len(figures) == 9
for figure in figures:
    assert figure.read_bytes() == (replay / "sprint7/figures" / figure.name).read_bytes(), figure
print("All nine figures matched")
PY
```

</details>
