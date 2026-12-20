# Proposal

## Why

`make check` 能校验 OpenSpec、规则加载和接手路径，但此前不运行单元测试，也没有任何静态检查（lint/format）：代码质量只能靠人工目检，且没有门禁收据。按 `docs/standards-adoption.md`，Ruff（0.17.8）是已判别为 ADOPT 的静态检查项，尚未落地。

## What Changes

- 把 85 项单元测试纳入 `make check`，并新增 `make test` 目标（已直接落地；新增门禁测试后共 89 项）。
- 新增 `scripts/verify_code_gate.py`：用固定版本 ruff 运行 `ruff check` 与 `ruff format --check`，范围 `scripts/` 与 `tests/`，产出绑定来源摘要与工具版本的 `evidence/code-gate.json` 收据。
- 在 `lifecycle_status.py` / `deployment.json` 的核验中加入 `code_gate`：未安装或未跑为 `NOT_RUN`/`BLOCKED`，违规为 `FAIL`，源码或版本变化使旧收据失效。
- 补齐正负测试：PASS 收据、违规、缺工具、来源变化；同步 START / PORTABLE / 采用表。

## Capabilities

### New Capabilities

- `code-quality-gate`: 静态检查与单元测试作为可复核门禁。

### Modified Capabilities

无。

## Impact

- 只影响本工作区的脚本、Makefile、测试、证据和文档。
- 需要安装 ruff 0.17.8（待批准）；不引入 Sonar 服务端，不改 Hermes 全局配置。
