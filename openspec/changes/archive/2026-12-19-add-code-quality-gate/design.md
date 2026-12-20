# Design

## Context

`make check` 已覆盖 OpenSpec 校验、规则加载探针和接手路径，但此前不跑单测、没有 lint。按 `docs/standards-adoption.md`，Ruff 为 ADOPT、Sonar Way 为 REFERENCE；本变更只落最薄的一层静态门禁。

## Goals / Non-Goals

Goals：把既有 85 项单测纳入 `make check`；用固定版本 ruff 做 `check` + `format --check`；产出来源绑定收据并被状态入口核销。

Non-Goals：不做类型检查（mypy/pyright 另行评估）；不做 Sonar 服务端；不自动修复代码；不把 lint 通过当作质量或收益证明。

## Decisions

1. **工具与版本**：ruff 0.17.8（2026-12-17 的 latest）；调用前核对 `ruff --version`，不符返回 `BLOCKED`，缺失返回 `NOT_RUN`。不做版本漂移的静默升级。
2. **范围**：只检查 `scripts/` 与 `tests/`；`ruff check` + `ruff format --check`。ruff 0.17.8 的默认启用规则极多（含 FURB/TRY/PLW/SIM/UP 等）且 format 改双引号，对既有代码冲击过大；改为在根 `ruff.toml` 固定最小集 `select = ["E4","E7","E9","F"]`、`line-length = 120`、`quote-style = "preserve"`，并做一次格式化。
3. **收据**：`evidence/code-gate.json`，`schema_version` 1，含 `at`、`result`、`tool`、`version`、`sources`（相对路径 → sha256）、各命令的退出码与 stdout/stderr 摘要、限制说明。收据校验循现有 `evidence_state.receipt_status` 语义：缺失 `NOT_RUN`，来源变化 `FAIL`。
4. **接入**：`make lint` 单独可跑；`check` 末尾追加 lint；`lifecycle_status` 与 `capture_deployment` 的 verification 增 `code_gate` 项（仅当收据存在且来源匹配为 PASS）。
5. **测试**：用假 ruff 夹具（同假 openspec 手法）覆盖正负路径，不要求测试机装有 ruff 才能跑。
6. **单元测试位置**：`make check` 追加 `python3 -m unittest tests.test_lifecycle tests.test_smoke tests.test_lifecycle_control`；测试夹具需带 `tests/` 桩并在调用子 make 时去掉 `MAKELEVEL/MAKEFLAGS`（父 make 会让子 make 往 stdout 打印目录行，破坏 JSON 解析）。
7. **缓存**：门禁调用 ruff 时加 `--no-cache`，避免在项目根留下 `.ruff_cache` 破坏只读核验。
8. **状态入口**：`lifecycle_status --verify` 跑 `verify_code_gate.py --no-write` 作为第 5 项检查；`evidence_overview` 与 `deployment_verification` 增 `code_gate` 收据核销。

## Risks / Trade-offs

- 引入外部工具依赖（ruff）→ 固定版本、失败为 NOT_RUN/BLOCKED，不静默通过。
- lint 规则可能引发大量修整 → 先只启用默认规则、按文件分批修；不扩大范围。
- 单测进入 check 会让其从 ~8s 变成 ~80s → 可接受；提供 `make test` 单独跑。
- 收据仍是普通 JSON，不是签名证明。

## Migration Plan

先安装并固定 ruff（待批准）→ 实现脚本与 Makefile 目标 → 跑收紧据并接入状态入口 → 跑测试与严格校验 → 归档。回滚：移除 `lint`/测试行与脚本即可，`make check` 回到旧行为。
