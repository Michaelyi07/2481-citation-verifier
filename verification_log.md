# Verification Log — CitationVerifier

All commands below were actually executed on 2026-12-10; raw
outputs are captured in `evidence/` (local absolute paths desynchronized to
`<venv-python>` / `<repo-root>` at capture time).

| # | Command | Purpose | Evidence |
|---|---|---|---|
| 1 | `python -m pytest -v` | unit tests, 28 passed | `evidence/pytest_output.txt` |
| 2 | `python verify_gates.py` | per-AC mechanical gates, ALL GATES: PASS (exit 0) | `evidence/gates_output.txt` |
| 3 | `python calibration/calibrate.py` | threshold grid re-run, selected t=0.15 (20/20 caught, 0/20 false flags) | `evidence/calibrate_output.txt` |

Environment: Windows (win32), Python 3.13.14, pytest 9.2.0, dedicated
virtualenv, no third-party runtime dependencies.
