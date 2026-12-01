# Working on the WSN simulator

This project compares shortest-hop, MTE, simplified AODV, and GEAR-based routing in a Python discrete-event simulator. Start with the locked decisions in section 2 of [plan.md](plan.md). Sections 4–8 define the simulator and experiments. Work in the order in section 9 and run each sprint’s “Done when” checks before marking it complete.

## Development workflow

- For interactive work, run `make up` to open Bash with the project environment active. Type `exit` to return to the calling shell.
- Run `make check` from the repository root to prepare the Python environment, check dependency consistency, and run pytest. Use `make help` to list targets. See the [environment setup guide](docs/superpowers/plans/2026-11-29-environment-setup.md) for prerequisites and troubleshooting.
- Follow the module layout and shared protocol interface in section 6. Write code, comments, and identifiers in English. Write the assignment report in Vietnamese.

## Simulation and experiment rules

- Use joules, meters, seconds, and bits throughout the simulator. Convert units at the reporting boundary.
- Centralize energy deductions and ledger entries in the network’s transmit, receive, and broadcast helpers. Track data and control separately. Their sum must equal the energy consumed by all non-sink nodes.
- Complete the transmission that depletes a battery, record the death, and exclude that node from subsequent routing. Apply the shared tie-break to equally ranked candidates where applicable: nearest neighbor first, then lowest node ID.
- Use `SeedSequence(seed).spawn(2)` to give topology its own random stream and traffic and protocol decisions the other. Compare protocols on the same topology and seed. Record the configuration and seed with each run.
- Use simulator output for reported results. Use the hand calculations in the plan to validate behavior, and treat hypotheses as questions for the experiments. For the main comparison, pair results across 30 shared seeds, report first node death as the primary lifetime metric, and show 95% confidence intervals.
