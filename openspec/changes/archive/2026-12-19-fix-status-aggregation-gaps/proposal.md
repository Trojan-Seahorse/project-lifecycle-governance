# Proposal

## Why

`add-code-quality-gate` 落地后复核发现三处聚合缺口：`lifecycle_status --verify` 的 PASS 汇总漏掉 `code_gate`（gate FAIL 时仍可报 PASS，已复现）；`delivery_status` 硬编码 `NOT_RUN`，从不读取 `deployment.json`；`--verify` 不运行单元测试。另有两处收据/清单不一致：`sources` 未含 `ruff.toml`/`verify_code_gate.py`/`tests/`，`deployment.json` 的 `evidence` 未列 `code-gate.json`。

## What Changes

- `verify()` 增 `code_gate` 与 `unit_tests` 两项；PASS 汇总 `check_names` 包含二者。
- `delivery_status` 从 `deployment.json` 读取，并与当前收据重算的 `deployment_verification` 比对：一致且 7 项全 PASS 才 PASS，否则 `NOT_RUN`/`FAIL`。
- `inspect()` 的 `sources` 加入 `ruff.toml`、`scripts/verify_code_gate.py` 与 `tests/**/*.py`。
- `build_manifest` 的 `evidence` 加入 `evidence/code-gate.json`；bundle `excluded` 加入 `.ruff_cache`。
- 新增回归测试：`--verify` 单测失败 → FAIL；`deployment.json` 不一致 → delivery_status FAIL。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `lifecycle-control-entry`: 聚合口径补齐 code_gate、unit_tests 与 deployment 交付状态。

## Impact

仅本工作区 `scripts/lifecycle_status.py`、`scripts/evidence_state.py`、`scripts/export_portable_bundle.py`、测试与文档；不改外部工具。
