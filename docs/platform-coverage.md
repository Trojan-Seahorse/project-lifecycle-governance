# 平台与技术栈覆盖矩阵

规则：只有在本工作区实际跑过、产出 PASS 收据的格子才写 ✅；未验证一律 `NOT_RUN`；做不到的写 ❌ 并给原因。
本表是快照；任何“支持”声明必须能指回证据文件。

## 宿主（跑这套工具链的机器）

| 宿主 | 状态 | 说明 |
|---|---|---|
| Linux x64（NAS，Python 3.14 + Node + Docker） | ✅ 已验证 | `make check`（106+ 测试）、`lifecycle_status --verify --smoke`、`evidence/*.json` |
| Windows | `NOT_RUN` | `windows_local_backend = NOT_RUN`；`Makefile` 依赖 GNU make + sh，`verify_perf.py` 的 `resource` 是 Unix-only；未跑过 |
| macOS | ❌ 未验证 | 无宿主；`make` 可另行安装但未验证 |

## 跨平台任务入口

| 入口 | 状态 | 说明 |
|---|---|---|
| `Makefile`（GNU make + sh） | ✅ Linux 已验证 | 既有入口 |
| `justfile`（just 1.60.0） | ✅ Linux 已验证 | 与 Makefile 同配方（check/status/lint/test/smoke/perf/gates）；Windows 仍未验证 |

## 技术栈（代码门禁）

| 栈 | 门禁 | 状态 | 备注 |
|---|---|---|---|
| Python 3.14 | ruff 0.17.8（E4/E7/E9/F）+ unittest | ✅ 已验证 | `ruff.toml`、`scripts/verify_code_gate.py`、`tests/` |
| Node / TypeScript | eslint + tsc + vitest | `NOT_RUN` | 模板 `docs/templates/stack-adapters/node.gates.json` |
| Android（Kotlin/Java） | Gradle: lint + ktlint + testDebugUnitTest | `NOT_RUN` | 模板 `.../android.gates.json`；需 Android SDK/JDK |
| Rust | cargo fmt --check + clippy + test | `NOT_RUN` | 模板 `docs/templates/stack-adapters/rust.gates.json`（未实测） |
| Go | gofmt + go vet + go test | `NOT_RUN` | 模板 `docs/templates/stack-adapters/go.gates.json`（未实测） |
| 任意其他栈 | 由 `gates.json` 声明（`scripts/run_gates.py`） | `NOT_RUN` | 见 `docs/templates/stack-adapter.md` |

## 目标平台（产物运行处）

| 目标 | 状态 | 原因 |
|---|---|---|
| Linux 服务 / NAS | ✅（本根脚本） | 本根实际运行 |
| Web（浏览器） | `NOT_RUN` | 无 Web 产物；E2E 需 Node + Playwright |
| Android 设备 / 模拟器 | ❌ 未验证 | 需 Android SDK + emulator（KVM/HAXM）或真机/云测 |
| iOS | ❌ 不支持 | 只有 macOS + Xcode 能构建 |
| Windows 桌面 | `NOT_RUN` | 需 Windows 宿主做构建/签名验证 |

## 不在范围

跨 OS 的 CI 矩阵（当前不是 git 仓库、无远端）、真机云测、商店发布流程。

## 宿主适配（adapter，非通用）

以下组件绑定 Hermes/NAS 宿主，只在本机可用；换宿主时按 `NOT_RUN` 处理而不是移植：

- `scripts/verify_project_rules.py`：走 Hermes 真实 prompt loader；导入失败 → `NOT_RUN`（退出码 2）。规则标题/条数读 `scaffold.json` 的 `project_rules`。
- `scripts/probe_bounded_handoff.py` 及 `evidence_state.py` 的 bounded 收据校验：依赖 `<HERMES_HOME>`、固定探针镜像、Docker 与 `hermes` 容器。
