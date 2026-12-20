# 待办与开放项（Backlog）

最后更新：2026-12-20。规则：只列“未做 / 未验证 / 可选增强”的项；做完就改状态或删掉；不把历史 PASS 当作现在的完成。
每条尽量给出出处（规格 / 文档 / 脚本），便于回查。
> 分类说明（2026-12-20）：这个仓库是**脚手架**，本身已自洽（`make check` PASS、`openspec validate` 严格校验通过；数量以实际命令输出为准）。
> 下面第 1 节不是“卡住脚手架”的东西，而是**只有真实项目 / 宿主才会产生的事实**（签核、性能预算、真实任务效果、Windows/Android 宿主、CI 推送等）——
> 按本方案自己的规则“没跑过就写 NOT_RUN”，它们只能等到用时再填。第 2 节是脚手架层的可选增强，随时可做。第 3 节明确不做。

## 0. 已完成（2026-12-20 从阻塞/OPEN 移出）

- **B-03**：本仓库新增 `gates.json`（lint / format / tests），`python3 scripts/run_gates.py --root .` → PASS，写 `evidence/gates.json`。
- **B-04**：装 `pre-commit 4.7.0`（`<HERMES_HOME>/bin/pre-commit` → `uv tool` 安装）；<项目A> 加 `.pre-commit-config.yaml`（check-json / check-yaml / check-merge-conflict / check-added-large-files / end-of-file-fixer / trailing-whitespace / local python-ast）；`pre-commit run --all-files` 全 PASS 并 `pre-commit install` 写入 `.git/hooks/pre-commit`；首次运行自动修了 22 个文件的尾空白/EOF（<项目A> 工作树未提交，可 `git checkout -- .` 退回）。
- **B-13**：<试点项目> 治理根已同步（2026-12-20）：`scripts/`、`tests/`、`ruff.toml`、`justfile`、`Makefile`、`docs/templates/` 从参考根复制；<试点项目> 根 `make check` rc=0（114 tests + code_gate）、`make smoke` rc=0、`openspec validate` 3+5 passed、`capture_deployment.py` 刷新（code_gate PASS）。备份在 `<HERMES_HOME>/cache/scratch/dsh-governance-backup-20261220.tar.gz`。
- **B-07（部分）**：装 `trivy 0.77.0`（sha256 `c9504e6f…`）与 `semgrep 1.190.0`；参考根基线：`trivy fs --scanners secret` → 0 结果；`semgrep scan --config auto`（327 规则 / 145 文件）→ 1 个 finding（`scripts/verify_acceptance.py` 的 non-literal-import）→ 已加固（test id 必须以 `tests.` 开头 + 模块文件必须在根内）+ nosemgrep 注记，复跑 0 findings。未接 CI。
- **O-01 / O-04 / O-06 / O-10**（2026-12-20，change `add-optional-enhancements` 已归档）：`verify_perf` 支持 `engine: hyperfine`（读 `results[0].summary.time_wall_clock.median`；缺工具 BLOCKED）；`verify_signoff` 支持 `--signers/--identity` 验签；新增 `scripts/bootstrap_root.py`；新增 `docs/maintenance-copy.md`。
- **O-08（部分）**：新增 `docs/templates/stack-adapters/rust.gates.json`、`go.gates.json`（模板，未实测）。

## 1. 使用期证据（真实项目 / 宿主才会产生，不是脚手架缺口）

| ID | 项 | 现状 / 阻塞 | 下一步 | 出处 |
|---|---|---|---|---|
| B-01 | 人工签核从未发生 | 没有任何 change 有 `signoff.json`；`verify_signoff.py` 对无触发变更返回 `SKIP`，对有 `risk_triggers` 的返回 `NOT_RUN` | 首个 `risk_triggers` 非空的变更由人写 `signoff.json` | `change-closeout` 规格 |
| B-02 | 性能预算从未声明 | 没有任何 change 有 `perf.json`；`verify_perf.py` 永远 `SKIP` | 有真实性能需求时写 `perf.json` + 跑 `make perf` | `perf-gate` 规格 |
| B-05 | 托管 CI 矩阵未接 | GitHub Actions 需要**远端托管**（GitHub/GitLab…），纯本地 git 用不了；<项目A> 与 <试点项目> 公开镜像（`dsh-remote`）有 GitHub origin（均无 workflows）；本地替代 = pre-commit hook / `just check` / 本地 CI（act 需 Docker） | 在 <项目A> 或 <试点项目> 公开镜像建 `.github/workflows`（ubuntu/windows/macos + 测试），或先只用本地 hook | 同上 |
| B-06 | Android Gradle 门禁未接 | 无 Android SDK / 无项目；仅模板 `android.gates.json` | 装 SDK 后跑 lint/ktlint/testDebugUnitTest | `docs/platform-coverage.md` |
| B-08 | iOS 目标不支持 | 只有 macOS + Xcode 能构建 | 保持 out of scope，除非有 macOS 宿主 | `docs/platform-coverage.md` |
| B-09 | Windows 宿主未验证 | `windows_local_backend = NOT_RUN`；`Makefile` 依赖 GNU make+sh；`python3` 命名未适配。已做：`verify_perf.py` 的 `resource` 改为可选导入（Windows 缺 `resource` 时 `max_rss_kb` 返回 FAIL 而非 import 崩溃） | 需 Windows 宿主实测；未测前保持 `NOT_RUN` | `docs/platform-coverage.md` |
| B-10 | macOS 宿主未验证 | 无宿主 | 同 B-09 | 同上 |
| B-11 | Windows 桌面目标构建/签名未验证 | 见 B-09 | 有 Windows 宿主后补 | 同上 |
| B-12 | 真实任务效果 / token / cost 未测 | `real_task_effectiveness = NOT_RUN`，`token_saving`/`cost_saving = null` | 真实模型试点 + 成本核算 | `deployment.json` |

> 复核记录（2026-12-20）：下游项目已接入治理根（见其根 `START.md`）；其自身的开放项记在各自根，不在此重复。

> git 项目勘察（2026-12-20）：本地多个项目为 git 仓库，其中部分没有远端；治理根自身不是 git 仓库，需要手工初始化。

## 2. 脚手架本体可选增强（现在可做）

（2026-12-20 质量核验后修订：仅保留“值得做、设计已说清”的项）

| ID | 项 | 说明（核验后） | 触发条件 | 出处 |
|---|---|---|---|---|
| O-03 | cosign / in-toto 签名 | 现为 ssh-keygen Ed25519 本地签名；keyless 需 OIDC/CI | 接入 CI 后 | `docs/stack-tooling-options.md` |
| O-05 | 覆盖矩阵自动校验 | 需先定义“证据列”schema：✅ 行必须带 evidence 路径，校验该文件存在且 result=PASS/当前摘要一致；现状只有文字 | 有多个栈接入后 | `docs/platform-coverage.md` |
| O-13 | CodSpeed / Bencher 连续基准 | 需 CI；CodSpeed 的 CPU 模拟机制未核实 | 入 CI 后 | `docs/stack-tooling-options.md` |

## 2b. 质量核验后降级 / 移出（2026-12-20）

- **O-02 `uv` 项目**：暂不需要——本仓库 0 第三方依赖，加 `pyproject/uv.lock` 是空仪式；保留条件“出现依赖时”。
- **O-07 多活动变更优先级规则**：不建议——OpenSpec 没有优先级数据源，自动选有选错风险；`NEEDS_SELECTION` 少见，保持人工选。
- **O-08 Rust / Go 模板**：已加模板；核验发现 **`gofmt -l` 退出码恒 0**（只是打印文件名）→ Go 模板 `fmt` gate 改为 `sh -c 'test -z "$(gofmt -l .)"'`（Linux/macOS；Windows 需改写）；本机无 `cargo`/`go` 未实测。
- **O-09 模式库（“最优写法库”）**：方向性设想，非脚手架待办——未设计、无边界，移出。
- **O-11 研究未核实条目**：已核——ISO/IEC 25010 为 2023 版（9 项特性）；Sonar Way 无单一规则数；Google Style Guides 存在。关闭。
- **O-12 PWF 采用局限**：只是记录（PWF 不采用），非待办。关闭。

## 3. 明确不做（非待办）

- 自动性能优化器（研究结论不支持作为默认）。
- 自动“精简重构 / 最优代码”改写。
- Bazel / Nx / Pants / SonarQube / MegaLinter。
- 覆盖率门禁（避免数字游戏）。
- 跨 OS CI 矩阵在当前非 git 仓库下不搭建。
