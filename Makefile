UNIT := python3 -m unittest discover -s tests

.PHONY: status check smoke test lint perf acceptance signoff gates workspace
status:
	@python3 scripts/lifecycle_status.py $(ARGS)
check:
	@if [ -z "$(CHANGE)" ]; then count="$$(openspec list --json | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["changes"]))')"; if [ "$$count" -gt 1 ]; then echo "Multiple active changes; pass CHANGE=<change-name>" >&2; exit 2; fi; fi
	@if [ -n "$(CHANGE)" ]; then python3 scripts/verify_resume_path.py --change "$(CHANGE)"; else python3 scripts/verify_resume_path.py; fi
	openspec doctor --json
	openspec validate --all --strict --no-interactive
	python3 scripts/verify_project_rules.py
	python3 scripts/verify_code_gate.py --root .
	$(UNIT)
smoke:
	python3 scripts/mechanism_smoke.py
test:
	$(UNIT)
lint:
	python3 scripts/verify_code_gate.py --root .
perf:
	python3 scripts/verify_perf.py --root . --change "$(CHANGE)"
acceptance:
	python3 scripts/verify_acceptance.py --root . --change "$(CHANGE)"
signoff:
	python3 scripts/verify_signoff.py --root . --change "$(CHANGE)"
gates:
	python3 scripts/run_gates.py --root .
workspace:
	python3 scripts/verify_workspace.py --root .
