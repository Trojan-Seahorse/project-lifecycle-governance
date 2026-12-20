# Cross-platform task entry (mirror of Makefile targets).
# Run `just --list` for the recipe list.

set shell := ["sh", "-c"]

unit := "python3 -m unittest discover -s tests"

default:
    @just --list

status *args:
    python3 scripts/lifecycle_status.py {{args}}

lint:
    python3 scripts/verify_code_gate.py --root .

test:
    {{unit}}

smoke:
    python3 scripts/mechanism_smoke.py

perf change="":
    python3 scripts/verify_perf.py --root . --change "{{change}}"

acceptance change="":
    python3 scripts/verify_acceptance.py --root . --change "{{change}}"

signoff change="":
    python3 scripts/verify_signoff.py --root . --change "{{change}}"

gates:
    python3 scripts/run_gates.py --root .

workspace:
    python3 scripts/verify_workspace.py --root .

check change="":
    #!/usr/bin/env sh
    set -e
    if [ -z "{{change}}" ]; then
      count="$(openspec list --json | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["changes"]))')"
      if [ "$count" -gt 1 ]; then echo "Multiple active changes; pass CHANGE=<change-name>" >&2; exit 2; fi
    fi
    if [ -n "{{change}}" ]; then python3 scripts/verify_resume_path.py --change "{{change}}"; else python3 scripts/verify_resume_path.py; fi
    openspec doctor --json
    openspec validate --all --strict --no-interactive
    python3 scripts/verify_project_rules.py
    python3 scripts/verify_code_gate.py --root .
    {{unit}}
