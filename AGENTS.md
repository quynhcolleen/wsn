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
