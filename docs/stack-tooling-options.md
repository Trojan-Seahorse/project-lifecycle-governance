# 跨栈/跨平台缺口的成熟方案评估（2026-12-20）

结论：方案不重造轮子——执行层用 `gates.json` + `scripts/run_gates.py` 留出统一接入位，
其余缺口按“成熟工具”补齐。下表只列能填补**当前真实缺口**的候选，不追求全栈全覆盖。

| 缺口 | 成熟方案 | 适配性 / 落点 | 建议 |
|---|---|---|---|
| 跨平台任务入口（`Makefile` 依赖 GNU make + sh） | `just`（Rust，跨平台 justfile）；`Task`（go-task，Taskfile.yml）；`mise tasks` | 高：命令换成 `just check`，Windows 原生可跑 | **建议引入 `just` 或 `Task` 之一**；或在 Windows 侧直接 `python scripts/...` |
| 工具链版本固定（现在靠手工剧本 `tooling-install.md`） | `mise`（原 rtx，替代 asdf；管 Python/Node/Java 版本 + tasks）；`uv`（Python 版本+依赖）；`corepack`/`fnm`（Node） | 高：一个 `mise.toml` 取代手工 sha256 剧本 | Python 栈先上 `uv`；多语言仓库上 `mise` |
| 多语言 lint/format 统一编排 | `pre-commit`（Python，跨平台，hook 固定 rev）；`MegaLinter`（重，Docker/npm）；`Trunk Check` | 高：每个栈挂对应 hook（ruff/eslint/clippy/ktlint） | **建议引入 `pre-commit`** 做本地门；是否进 `make check` 再定 |
| 跨 OS / 多平台 CI 矩阵（Windows/macOS/Android emulator） | GitHub Actions matrix（ubuntu/windows/macos-latest）+ `reactivecircus/android-emulator-runner`；GitLab CI；Buildkite；`Dagger`（本地与 CI 同一套 container pipeline） | 需先有 git 仓库 + 远端（当前工作区非 git）；Dagger 可本地先跑但要 Docker | **等入 git 后上 GitHub Actions**；本地先用既有 Docker 探针 |
| Android 构建/测试/签名 | Gradle（lint、testDebugUnitTest）+ ktlint / detekt + `connectedAndroidTest`（模拟器/真机）+ Fastlane（签名/发布）+ Firebase Test Lab / Maestro（设备测试） | 中：Gradle 命令可被 `gates.json` 直接包裹；设备/模拟器需宿主与硬件 | 先接 Gradle 三项（见 `stack-adapters/android.gates.json`）；instrumented 标 `required: false` |
| Python 多环境测试矩阵 | `tox` / `nox` / `uv run` 矩阵 | 高 | Python 多版本时用 `uv`；单版本不需要 |
| 性能测量（我们的 `verify_perf.py` 是简化版） | `hyperfine`（跨平台，`--export-json`）；`pytest-benchmark`；`criterion`（Rust）；`JMH`（Java）；`CodSpeed` / `Bencher`（CI 连续基准） | 高：`hyperfine` 可替换测量核心并保留我们的收据判定；CodSpeed 需 CI | 测量核心可换 `hyperfine`；收据体系保留 |
| 证据签名 / 溯源 | `Sigstore cosign`（keyless，GitHub OIDC）；`in-toto` attestations；`SLSA` 生成器 | 现有 ssh-keygen Ed25519 已可用；上 CI 后 cosign 更标准 | 保持现状；入 CI 再接 cosign |
| 多语言静态质量 / 安全 | `Semgrep`（多语言，本地可跑）；CodeQL（GH Actions）；SonarQube/SonarCloud（重）；Trivy / Syft / Grype（依赖与 SBOM） | Semgrep/Trivy 轻量；Sonar 重 | 安全扫描先上 `Semgrep` + `Trivy`（按需） |
| 覆盖率 | `coverage.py` + Codecov（CI） | 中 | 暂不设覆盖率门（避免数字游戏） |
| 单仓多包/缓存加速 | Nx / Turborepo / Bazel / Pants | 低：单机小仓库收益低、复杂度高 | **不引入** |

## 不引入清单（明确）

- `Bazel` / `Pants` / `Nx`：为大型多语言 monorepo 设计，单机个人项目收益为负。
- `SonarQube`：需要常驻服务和数据库；我们已有确定性门禁 + 收据。
- `MegaLinter`：全家桶式，规则数量与噪声过大。
- 任何“自动优化代码”脚手架：研究结论不支持作为默认（见上一轮分析）。

## 与 `gates.json` 的关系

`gates.json` 是**接入位**不是工具：外部工具（just / pre-commit / hyperfine / Gradle …）的输出都能作为 `command` 被包进来，
统一产出 `evidence/gates.json` 收据。覆盖矩阵（`docs/platform-coverage.md`）只认“本机实际跑过 PASS 的收据”。

## 本轮落地（2026-12-20）

| 推荐项 | 状态 | 证据 |
|---|---|---|
| `just` | ✅ 已装 1.60.0 + `justfile`（Linux 验证；Windows NOT_RUN） | `justfile`、`JustfileChecks` |
| `uv` | ✅ 已装 0.14.0（本仓库无第三方依赖，未启用 pyproject） | `tooling-install.md` |
| `hyperfine` | ✅ 已装 2.0.0（`verify_perf` 测量核心未换） | `tooling-install.md` |
| `pre-commit` | ⏸ 未装（需要 git 仓库） | — |
| GitHub Actions matrix | ⏸ 未接（无 git 远端） | — |
| Gradle 三项 | ⏸ 未接（无 Android SDK）；有模板 `stack-adapters/android.gates.json` | — |
| Semgrep / Trivy | ⏸ 未装 | — |
| cosign | ⏸ 保持 ssh-keygen | `sign_receipt.py` |
