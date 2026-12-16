# Contributing

1. Run `./scripts/setup.sh`. It checks your tools, turns on the secret-scan commit hook and runs the
   tests.
2. Write a failing test first, then the change.
3. Run `cd server && uv run --extra dev pytest -q`. Tests that need Kani are skipped when it is
   missing, so install it before changing anything that affects a verdict.

The rules that matter most are in [AGENTS.md](AGENTS.md): never report `verified` unless Kani proved
it, and always state the bounds.

New demo cases are welcome. Each needs a real weakness class, a concrete failing input from Kani and
a patch that passes the same harness.
