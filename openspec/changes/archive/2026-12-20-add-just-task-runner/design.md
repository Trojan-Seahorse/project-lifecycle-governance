# Design

## Context

覆盖矩阵显示宿主只有 Linux 验证；`Makefile` 的 `if [ ... ]` 等 sh 语法在 Windows 不可用。评估推荐 `just`。

## Decisions

1. **just 1.60.0**（musl 静态二进制，sha256 `c8f0c3c4…`）装 `<HERMES_HOME>/bin/just`；`justfile` 用 `set shell := ["sh", "-c"]`，配方与 Makefile 一一对应（check 用 shebang recipe 保持多行逻辑）。
2. **hyperfine 2.0.0**（sha256 `38e59087…`）与 **uv 0.14.0**（官方 sha256 `faea6f7a…` 校验一致）同样装 `<HERMES_HOME>/bin`；本仓库无第三方依赖，uv 暂未启用（无 pyproject），hyperfine 供 bench 使用（可选）。
3. **不引入** pre-commit（需 git 仓库）、GitHub Actions（无 git 远端）、Gradle（无 Android SDK）→ 覆盖矩阵继续 `NOT_RUN`。
4. **测试**：解析 justfile 确认 7 个配方存在；若 `just` 可用则真跑 `just lint` 断言 PASS。
5. 文档更新：tooling-install 增加三节固定命令；platform-coverage 注明跨平台入口已装（Linux 验证）/ Windows 未验证；stack-tooling-options 增加落地状态。

## Risks / Trade-offs

- justfile 与 Makefile 双入口可能漂移 → 测试只覆盖配方存在性；漂移风险记录在文档。
- `just` 的 Windows shell 语义未实测 → 不打 ✅。
