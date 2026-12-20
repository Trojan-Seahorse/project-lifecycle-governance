# Proposal

## Why

当前门禁只覆盖 Python + Linux 宿主。要让任意技术栈/平台能接入，需要一层“声明式门禁”接入位，并诚实记录哪些栈/平台验证过、哪些没有。用户原则：不追求全栈全覆盖，只把方法层做成栈无关；执行层按需适配、实测才算数。

## What Changes

- 新增 `scripts/run_gates.py`：读根 `gates.json`（`schema_version` 1、`stack`、`gates[]`），逐条运行命令并写 `evidence/gates.json` 收据；缺 `gates.json` → `SKIP`；不合法 → `FAIL`；`--no-write` 不写。
- 新增 `docs/templates/stack-adapter.md` 与 `docs/templates/stack-adapters/{python,node,android}.gates.json` 样例。
- 新增 `docs/platform-coverage.md` 覆盖矩阵：只有跑过 PASS 的格子写 ✅，其余 `NOT_RUN` / ❌。
- 新增 `docs/stack-tooling-options.md`：跨栈/跨平台缺口的成熟方案评估（just/Task、mise/uv、pre-commit、GitHub Actions、Gradle/ktlint、hyperfine、cosign 等）。
- 新增 `GatesRunnerChecks` 6 项测试。

## Capabilities

### New Capabilities

- `stack-adapters`: 声明式门禁（gates.json）与统一收据。

## Impact

本工作区脚本、测试、docs 模板与文档；不引入外部依赖，不改 Makefile 默认行为。
