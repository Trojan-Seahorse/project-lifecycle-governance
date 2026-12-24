# 项目工程治理试点

目标：用外部公开方案形成适度、可验证的全周期开发流程，减少重复调查和可避免的返工。

项目全生命周期阶段：试点建设与验证（工作区层面）；运营移交、持续运营和退役状态待真实业务采用证据与后续治理决定。

当前阶段：OpenSpec 2.4.1 与自动项目入口已启用；Planning with Files 3.32.1 经三组测试及独立复核后暂缓默认采用，保持未安装。已有入口和OpenSpec在办任务作为单一接手路径。暂无质量或 token 节省的实证结论。

会话层总入口：Hermes 全局 skill `project-lifecycle-governance`（任何工作根可用，描述状态/验证/证据/归档/新根铺开），并配合本文件的 `make status` 命令入口。

唯一接手入口：`make status` 汇总当前项目阶段、OpenSpec 在办变更、原任务来源和下一项；支持 `make status ARGS="--json"` 输出结构化结果、`make status ARGS="--change <变更名>"` 显式选择变更，默认只读。多项在办变更时必须先选定，不会自动挑选。

独立验证：`make check CHANGE=<变更名>` 检查工作区规格、规则加载、选定任务，运行单元测试与 `verify_code_gate.py` 静态门禁（ruff 0.17.8，规则见 `ruff.toml`）；不指定 CHANGE 时按 OpenSpec 当前活动变更集合检查。`make lint` 可单独跑静态门禁。`make status ARGS="--verify"` 显式运行 doctor/严格规格/规则加载/code_gate/unit_tests 检查（规则加载与 code_gate 使用 --no-write）；`make status ARGS="--verify --smoke"` 显式执行合成演练并写入证据。状态查询不自动运行验证，也不把任务勾选、结构完整或旧收据提升为当前 PASS。

入口：`openspec list --json` 查看变更；`openspec doctor --json` 检查根；`openspec validate --all --strict --no-interactive` 校验规格；`make check CHANGE=<变更名>` 校验规格、自动规则加载及指定原任务接手路径；多个在办变更必须显式指定 CHANGE；`make smoke` 运行合成机制演练。

事实位置：行为规格 `openspec/specs/`；在办任务 `openspec/changes/`；证据 `evidence/`；工具版本/安装路径 `deployment.json`；研究修正和试点规则 `docs/计划复查与落地方案.md`；公有标准采用表 `docs/standards-adoption.md`；方案总览 `docs/architecture.md`。
变更收尾：`python3 scripts/verify_acceptance.py --change <名>` 静态校验验收条款↔测试映射（测试命名/断言/路径）与 rollback；`python3 scripts/verify_signoff.py --change <名>` 校验签核收据（有 risk_triggers 无签核 NOT_RUN；无触发 SKIP；证据变 FAIL）；`python3 scripts/sign_receipt.py sign|verify` 可选 Ed25519 签名。性能门：仅有 `perf.json` 的变更跑 `make perf CHANGE=<名>`（无预算 SKIP；只测量不优化）。跨栈门禁：任意栈仓库可放 `gates.json`，`python3 scripts/run_gates.py --root .` 逐条执行并写 `evidence/gates.json`（无 gates.json → SKIP）；跨平台入口有 `justfile`（`just check` / `just lint` / `just status`，与 Makefile 同配方；just 1.60.0 已装）；覆盖矩阵 `docs/platform-coverage.md`，成熟方案评估 `docs/stack-tooling-options.md`。模板见 `docs/templates/`。

可移植交付：`PORTABLE.md` 说明源码包范围、已测与未测边界；`python3 scripts/export_portable_bundle.py --output <路径>` 导出带固定清单的 tar 包，排除 `deployment.json` 与 `evidence/`。解包后须在新工作根重新运行严格规格校验、`make check` 和 `make smoke`；源宿主收据不能当作新根 PASS。

自动入口：AGENTS.md 已按本次明确授权写入；新进程验证为 loaded，六条规则完整进入提示，工作区外不加载。证据见 `evidence/project-rules-load.json`。现有会话不重建提示；后续从本目录启动的新会话自动读取。

专用 Hermes 会话：从本目录启动 `hermes -p <profile> --in "<project-root>"`。此 profile 只保留 terminal/file/skills/delegation，安装本项目所需的 OpenSpec 技能；关闭 memory、user profile、curator、Web、浏览器、代码执行、MCP 和 cron。它与默认 profile 分开保存配置和会话，但 Hermes 仍可能回退读取默认 profile 的登录凭据，不能视为凭据隔离。

开放项：真实任务的恢复质量、作用域遵守、缓存和完整成本尚待验证；Windows Desktop 本地后端尚未安装。完整待办列表见 `docs/backlog.md`。PWF原版校验命令/资产、编辑后签注、重复状态与历史帧累积的采用局限见 `docs/长任务恢复-采用决策.md`。

当前无在办变更：加固变更已归档为 `2026-12-19-harden-lifecycle-verification`（8/8 项，主规格新增 3 项、修改 1 项）；代码质量门禁已归档为 `2026-12-19-add-code-quality-gate`（8/8 项，新增 `code-quality-gate` 规格 3 项要求）；聚合口径补齐已归档为 `2026-12-19-fix-status-aggregation-gaps`（修改 2 项要求）。收尾工具包已归档为 `2026-12-20-add-closeout-kit`（新增 `change-closeout` 规格 3 项要求）。风险触发签核已归档为 `2026-12-20-risk-triggered-signoff`（修改 2 项要求：signoff 改为 risk_triggers 触发，无风险 SKIP）。性能测量门已归档为 `2026-12-20-add-perf-gate`（新增 `perf-gate` 规格 2 项要求）。跨栈适配与覆盖矩阵已归档为 `2026-12-20-add-stack-adapter-runner`（新增 `stack-adapters` 规格 2 项要求）。跨平台任务入口已归档为 `2026-12-20-add-just-task-runner`（`stack-adapters` 新增 Cross-platform task entry）。可选增强已归档为 `2026-12-20-add-optional-enhancements`（新增 hyperfine 引擎 / 签核验签 / root-bootstrap 三项要求）。收尾出口与规则配置已归档为 `2026-12-20-add-closeout-surface-and-scaffold-config`（`closeout` 汇总与 NOT_RUN 映射、Makefile/justfile 收尾入口、`scaffold.json` 规则期望）。

下一步：从本目录新会话自动读 AGENTS/START，再先执行 `make status`；多项变更时用 `make status ARGS="--change <变更名>"` 指定。每个 `openspec/changes/<name>/tasks.md` 仍是其变更的唯一任务正本；不另建task_plan.md。按 `docs/试点协议.md` 做隔离真实任务观察。此前独立 Agent 接手越界的历史 FAIL_SCOPE 仍保留；本轮CLI读取验证不替代模型行为评估。

撤回：停用本目录的试点入口即可；保留规格与证据。具体清理范围见 `docs/回滚与升级.md`。
