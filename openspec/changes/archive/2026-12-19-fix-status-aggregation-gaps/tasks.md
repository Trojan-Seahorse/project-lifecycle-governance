# Tasks

## 1. Aggregation fixes

- [x] 1.1 `verify()` 增 `code_gate` 与 `unit_tests`，PASS 汇总包含二者
- [x] 1.2 `delivery_status` 读 `deployment.json` 并与当前收据重算比对（不一致 FAIL、缺失 NOT_RUN）
- [x] 1.3 `sources` 增 `ruff.toml`、`scripts/verify_code_gate.py`、`tests/**/*.py`
- [x] 1.4 `build_manifest` 的 evidence 增 `evidence/code-gate.json`；bundle excluded 增 `.ruff_cache`

## 2. Tests and delivery

- [x] 2.1 回归测试：`--verify` 单测失败 → FAIL；deployment 不一致 → delivery_status FAIL
- [x] 2.2 `make check`、`make smoke`、`capture_deployment`、严格校验重跑并归档
