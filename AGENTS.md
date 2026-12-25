# Working on the WSN simulator

This project compares shortest-hop, MTE, simplified AODV, GEAR-based routing, and ARPEES relay selection in a Python discrete-event simulator. Sprint 7 covers only the first four. Start with the locked decisions in section 2 of [plan.md](plan.md). Sections 4–8 define the simulator and experiments. Work in the order in section 9 and run each sprint’s “Done when” checks before marking it complete.

## Development workflow

- For interactive work, run `make up` to open Bash with the project environment active. Type `exit` to return to the calling shell.
- Run `make check` from the repository root to prepare the Python environment, check dependency consistency, and run pytest. Use `make help` to list targets. See the README for [prerequisites](README.md#bắt-đầu) and [troubleshooting](README.md#khắc-phục-lỗi-thiết-lập).
- Follow the module layout and shared protocol interface in section 6. Write code, comments, and identifiers in English. Write the assignment report in Vietnamese.

## Simulation and experiment rules

- Use joules, meters, seconds, and bits throughout the simulator. Convert units at the reporting boundary.
- Centralize energy deductions and ledger entries in the network’s transmit, receive, and broadcast helpers. Track data and control separately. Their sum must equal the energy consumed by all non-sink nodes.
- Complete the transmission that depletes a battery, record the death, and exclude that node from subsequent routing. Apply the shared tie-break to equally ranked candidates where applicable: nearest neighbor first, then lowest node ID.
- Use `SeedSequence(seed).spawn(2)` to give topology its own random stream and traffic and protocol decisions the other. Compare protocols on the same topology and seed. Record the configuration and seed with each run.
- Use simulator output for reported results. Use the hand calculations in the plan to validate behavior, and treat hypotheses as questions for the experiments. For the main comparison, pair results across 30 shared seeds, report first node death as the primary lifetime metric, and show 95% confidence intervals.

## Testing

- Use `.venv/bin/python -m pytest <test_file_or_node_id>` for targeted tests. Use `make check` for the full suite and dependency check.
- Skip unavailable commands (format — N/A, lint — N/A, typecheck — N/A, build — N/A).

**Test tiers**

- Tier 0 — After every edit, run available format, lint, and type checks. Limit tests to the touched file or module.
- Tier 1 — Before reporting completion, run affected modules’ tests and tests covering the new or changed behavior.
- Tier 2 — Before a commit or PR, or when changing shared code, run the full unit suite and the build if available.
- Tier 3 — Leave integration, end-to-end, and performance tests to CI by default.

**Minimum checks by change**

- Docs, comments, or local renames — Skip tests. Run only available lint and build commands.
- Logic in one module — Run that module’s unit tests.
- Interface, schema, or shared function — Run the module’s tests and all callers’ tests. Apply Tier 2 for shared code.
- Config, dependency, or build changes — Run the build if available and the smoke test with `.venv/bin/python -m pytest tests/test_environment.py`.
- Bug fixes — Write a regression test first, observe it fail for the reported bug, fix the bug, and keep the passing test.
- Features — Test the main behavior and relevant empty inputs, boundaries, and error paths.

**Test discipline and reporting**

- Reserve the full suite for Tier 2. Add tests only for changed behavior. Avoid implementation-detail assertions and mocks that mirror the code.
- Stop after three fix-and-retest cycles on the same failure. Report the root cause, or the evidence if the cause is unknown. Report flakes without blind retries.
- Preserve failing tests. Never weaken, delete, or skip one to obtain a pass. If a test is wrong, explain why explicitly.
- Read the actual output of the applicable verification commands before claiming completion.
- End every task by reporting commands run, pass/fail results and counts, what was untested and why, and any flaky or pre-existing failures observed.
