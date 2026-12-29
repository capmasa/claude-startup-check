# Changelog

## 0.1.0 (not released yet)

First version packaged for PyPI.

- `claude-startup-check`: compares what Claude Code loads at startup under three settings (same code as `startup.py`).
- `claude-startup-check wakecheck`: tests a pre-run check for scheduled agent runs (same code as `wakecheck.py`, experimental, macOS and Linux).
- `claude-startup-check repeat`: counts repeated steps and hidden check failures in local history (same code as `repeat.py`).
- The three scripts still run as single files, for example `python3 startup.py`.
