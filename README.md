# project-lifecycle-governance

项目全生命周期治理脚手架：以 **OpenSpec** 作为规格与任务的正本，用**证据收据 + 门禁 + 验收/签核 + 可移植包**把一次改动从需求到归档串成可检查、可追溯的闭环。

- 方法层栈无关（任意语言/平台都能用）；执行层通过 `gates.json` 按栈声明。
- 只做“验”，不做自动优化；不依赖任何模型即可运行。
- 所有结论都带状态：`PASS` / `FAIL` / `BLOCKED` / `NOT_RUN` / `SKIP`；没跑过就是 `NOT_RUN`。

## 目录

| 路径 | 用途 |
|---|---|
| `AGENTS.md` | 项目规则（Agent 入口规则） |
| `START.md` | 接手入口：阶段、事实位置、下一步 |
| `openspec/specs/` | 行为规格正本 |
| `openspec/changes/` | 在办变更（`changes/archive/` 为归档） |
| `scripts/` | 检查与收据工具（生命周期入口、代码门、验收/签核、性能门、跨栈门、打包） |
| `tests/` | 对工具的单元测试 |
| `docs/` | 架构、平台覆盖、标准采用、待办；`docs/templates/` 为模板 |
| `Makefile` / `justfile` | 统一任务入口（`just` 为跨平台镜像） |
| `gates.json` | 本仓库的跨栈门声明 |
| `scaffold.json` | 项目规则期望（标题、条数）与 `workspace` 白名单扩展 |
| `ruff.toml` | Python 代码门配置 |
| `PORTABLE.md` | 移植/使用说明 |
| `LICENSE` | 许可（CC BY-NC-SA 4.0） |

## 快速开始（新项目根）

1. 克隆或解包本仓库到你的项目根。
2. 准备工具：`python3`、`openspec` 2.4.1、`ruff` 0.17.8；可选 `just`。安装剧本见 `docs/templates/tooling-install.md`。
3. 改 `AGENTS.md` 为你的项目规则，并同步 `scaffold.json` 的 `project_rules.title` / `project_rules.rules`；把 `START.md` 的「项目全生命周期阶段：」行改成你的阶段；根目录带额外文件/目录时登记到 `scaffold.json` 的 `workspace.root_files` / `workspace.root_dirs`。
4. 跑 `make check`（或 `just check`）。
5. 新改动：`openspec new change <name>`，写 `proposal.md` / `design.md` / `specs/` / `tasks.md`；
   收尾：`make acceptance CHANGE=<name>`、`make signoff CHANGE=<name>`（需要时）、`make perf CHANGE=<name>`、`make gates`。

## 常用命令

| 命令 | 作用 |
|---|---|
| `make status` / `just status` | 只读状态（`ARGS="--verify --smoke"` 运行验证） |
| `make check` / `just check` | 规则 → 规格严格校验 → 代码门 → 单元测试 |
| `make smoke` | 合成机制演练 |
| `make lint` | 代码质量门（ruff 0.17.8） |
| `make perf CHANGE=<名>` | 有 `perf.json` 才测性能（无预算 SKIP） |
| `make acceptance CHANGE=<名>` | 验收条款 ↔ 测试映射 + rollback 校验 |
| `make signoff CHANGE=<名>` | 签核收据校验（可选 Ed25519 签名） |
| `make gates` / `just gates` | 跨栈门禁（读 `gates.json` 写 `evidence/gates.json`） |
| `make workspace` / `just workspace` | 根目录布局检查（`verify_workspace.py`；约定见 `docs/templates/file-organization.md`） |

## 新根启动（可移植包）

```sh
python3 scripts/export_portable_bundle.py --output /tmp/repo.tar.gz
python3 scripts/bootstrap_root.py --bundle /tmp/repo.tar.gz --dest /path/to/new-root
```

## 平台与适配

- 已在 Linux + Python 3.14 上实跑验证；其他平台/技术栈状态见 `docs/platform-coverage.md`（多为 `NOT_RUN`）。
- 两个 Hermes 适配件：`verify_project_rules.py`（读取 Hermes prompt loader；导入失败返回 `NOT_RUN`）与 `probe_bounded_handoff.py`（需要 Hermes 宿主与 Docker）。
- `Makefile` 依赖 POSIX `sh`；Windows 可用 `justfile`。
- 报告模板：`docs/templates/full-process-audit-report.md`（全流程审核报告）、`docs/templates/stage-report.md`（阶段性报告）。
- 过程纪律：`docs/templates/process-disciplines.md`（需求澄清 / 先复现再修 / 根因调查 / 写 skill 先看基线 / 防合理化表）。

## 许可

本仓库代码与文档以 CC BY-NC-SA 4.0 发布（见 `LICENSE`）。

## 说明

本仓库（参考根）是通用脚手架：宿主路径与内部项目名以占位符表示（`<project-root>`、`<HERMES_HOME>`、`<试点项目>` 等）；Hermes 适配器读取环境变量 `HERMES_HOME`（缺省 `~/.hermes`）；`evidence/`、`deployment.json` 等运行期状态不入库。
