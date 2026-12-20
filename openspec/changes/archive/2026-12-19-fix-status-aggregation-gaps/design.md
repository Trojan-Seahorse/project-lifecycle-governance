# Design

## Context

`lifecycle_status` 的 `--verify` 曾把 `code_gate` 排除在 `check_names` 外（audit-probe 复现：gate FAIL 而 result PASS）。`delivery_status` 固定 `NOT_RUN`，`deployment.json` 的 `verification` 从未被入口消费。

## Goals / Non-Goals

Goals：让 `--verify` 的 PASS 包含 code_gate 与 unit_tests；让 delivery_status 来自可读回、与当前收据一致的 deployment.json。

Non-Goals：不把 business_adoption / real_task_effectiveness / token / cost 变成自动 PASS；不改变五态语义。

## Decisions

1. **`verify()` 增两项**：`code_gate`（`--no-write`）与 `unit_tests`（`python3 -B -m unittest tests.test_lifecycle tests.test_smoke tests.test_lifecycle_control`，timeout 600）。缺失 `tests/` 目录 → `BLOCKED`。
2. **PASS 汇总**：`check_names = [openspec_doctor, strict_spec_validation, project_rule_loading, code_gate, unit_tests]`（`--smoke` 再追加 mechanism_smoke）。
3. **delivery_status**：读 `deployment.json`；`workspace` 必须等于当前根、`verification` 是对象；用 `evidence_state.deployment_verification(root)` 重算 7 个键（new_process / synthetic_mechanism / project_rules_prompt_loading / resume_path / bounded_tools / bounded_agent_handoff / code_gate），记录值与当前重算一致且全 PASS → PASS；不一致或读不了 → FAIL；文件缺失 → NOT_RUN。
4. **business_adoption**：只从 manifest 的同名字段读（当前 manifest 无此字段 → NOT_RUN），不从结构检查推断。
5. **sources**：`ruff.toml`、`scripts/verify_code_gate.py`、`tests/**/*.py` 纳入 `inspect()` 的 sources。
6. **manifest evidence**：`build_manifest` 的 evidence 集合加 `evidence/code-gate.json`；bundle excluded 加 `.ruff_cache`。

## Risks / Trade-offs

- `--verify` 变慢（+ ~2 分钟单测）→ 明确是显式命令，默认 `make status` 仍只读快速。
- `delivery_status` 依赖 deployment.json 与当前收据一致 → 任何收据变化使 delivery FAIL，直到重跑 `capture_deployment.py`（符合“来源变化即失效”）。

## Migration Plan

直接修改并加测试；`make check`、`openspec validate --all/--archived --strict`、`capture_deployment` 重跑后归档本 change。
