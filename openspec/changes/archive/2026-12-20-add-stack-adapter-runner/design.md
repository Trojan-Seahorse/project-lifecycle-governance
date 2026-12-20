# Design

## Context

`make check` 与 `verify_code_gate.py` 只认 Python；换栈/换宿主都需要手工改脚本。需要“接入位”而不是“更多硬编码”。

## Decisions

1. **gates.json**：`schema_version` 1；`stack` 可选字符串；`gates` 非空列表，每项 `id` 唯一、`command` 非空字符串数组、`required` 布尔默认 true。校验失败 → `FAIL`。
2. **执行**：`subprocess.run(command, cwd=root, timeout=900)`；记录 `exit_code`、`duration_ms`、`status`、`stderr_tail`。总结果：所有 required gate PASS 才是 PASS；optional gate 失败仅记录。
3. **收据** `evidence/gates.json`：`gates[]`、`sources`（gates.json sha256）、`environment`、`limits`（本机执行、只在产出 PASS 收据的宿主算已验证）。
4. **不默认接入**：本仓库不写 `gates.json`（继续走 verify_code_gate），`run_gates.py` 对无 gates.json 返回 `SKIP`——示例与测试在临时根验证。
5. **覆盖矩阵** `docs/platform-coverage.md`：规则写在文首（只有实测 PASS 才 ✅）；登记 Python/Linux ✅，Node/Android/Rust/Go/Windows/macOS 为 NOT_RUN 或 ❌。
6. **成熟方案** `docs/stack-tooling-options.md`：just/Task、mise/uv、pre-commit、GitHub Actions matrix、Gradle+ktlint、hyperfine、cosign、Semgrep/Trivy；Bazel/Nx/Sonar/MegaLinter 列入不引入。

## Risks / Trade-offs

- gates.json 的 command 不做沙箱，等于在根目录跑任意命令 → 与 Makefile 一样是受信内容；不用于不可信输入。
- 平台差异（gradlew.bat、python vs python3）不假装通用，写在适配器文档里。
- 覆盖矩阵是快照，会过期 → 要求任何 ✅ 声明能指回证据，暂不做自动化校验。
