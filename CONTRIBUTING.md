# Contributing

1. Create a virtual environment: `./scripts/install.sh`
2. Make your change and add tests.
3. Run everything: `./scripts/run_tests.sh` (Python tests, Bash tests, ShellCheck if installed).
4. Open a pull request. CI must pass.

Guidelines: keep the Python package free of runtime dependencies, keep exit codes
(`0/1/2/3`) stable, and read system data through the `proc_root` parameter so it stays testable.
