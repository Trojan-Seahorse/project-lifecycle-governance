# Tasks

## 1. Read-only control plane

- [x] 1.1 Implement `scripts/lifecycle_status.py` to inspect the real project root, read OpenSpec list/apply JSON and expose conservative lifecycle states; verify with `python3 -m unittest discover -s tests -p 'test_lifecycle_control.py'` across idle, selection, ready, all-done, blocked, invalid-root, task/progress conflict, changed project stage and stale-source cases.
- [x] 1.2 Implement safe optional receipt writing/reading bound to source hashes; verify missing, corrupt, changed-source, changed-root, changed-selection and outside-root receipts fail closed in the focused test suite.

## 2. Project entry and handoff

- [x] 2.1 Add `make status` with explicit JSON/change/verification arguments and preserve existing `check` and `smoke` behavior; verify the documented commands run in a fresh shell.
- [x] 2.2 Update `START.md` and rollback/deployment guide with the single entry, source-of-truth map, multi-change selection rule, read-only default, failure states and rollback; verify all cited paths and commands exist.
- [x] 2.3 Add focused tests for human and JSON output, CLI exit codes, explicit verification/smoke root isolation, read-only default and project-root portability; run focused tests and `make check CHANGE=unify-lifecycle-control-entry`.

## 3. Integration handoff

- [x] 3.1 Re-open the status from a new process, review OpenSpec root, active changes, task sources and receipts; run `openspec validate --all --strict --no-interactive` and `make check`, record exact outcomes and retain real blockers without changing the existing `harden-lifecycle-verification` task source.

## Workflow follow-up

- Archive this change after review requirements are satisfied, then verify the archived state and main specs.
