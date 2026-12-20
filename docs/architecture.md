# 方案总览（架构）

以 **OpenSpec 的「变更」** 为唯一组织单元，把「规格 → 任务 → 验证 → 收据 → 状态 → 归档 → 收尾」串成一条闭环；分为三层：**内圈**（接进 `make check` 与 `lifecycle_status` 的验证链）、**外圈**（按需调用的收尾/性能/跨栈门，已接入 make 入口并出现在 `status` 的 `closeout` 段）、**adapter**（绑定具体宿主的适配件）。

## 总图

```mermaid
flowchart TD
  A["AGENTS.md + START.md"] --> B["openspec/changes/<name>: proposal · design · specs · tasks"]
  B --> C["make check / just check"]
  C --> C1["verify_resume_path"]
  C --> C2["openspec doctor + validate --all --strict"]
  C --> C3["verify_project_rules (Hermes adapter)"]
  C --> C4["verify_code_gate (ruff 0.17.8)"]
  C --> C5["unittest discover -s tests"]
  C --> C6["make smoke → mechanism_smoke"]
  C1 & C2 & C3 & C4 & C5 & C6 --> D["evidence/*.json 收据（sha256 绑定）"]
  D --> E["capture_deployment.py → deployment.json"]
  E --> F["lifecycle_status.py --verify"]
  B --> G["外圈（按需）"]
  G --> G1["verify_acceptance (acceptance.json)"]
  G --> G2["verify_signoff / sign_receipt (signoff.json)"]
  G --> G3["verify_perf (perf.json)"]
  G --> G4["run_gates (gates.json)"]
  G --> G5["bootstrap_root (bundle)"]
  G1 & G2 --> F
  D --> H["export_portable_bundle.py → 可移植包"]
  H --> G5
```

## 人读报告模板

- 全流程审核报告：`docs/templates/full-process-audit-report.md`
- 阶段性报告：`docs/templates/stage-report.md`

模板只描述结构与填写规则（实测值、五态、证据指针），不写死任何项目的数据；任何根按自己的 `lifecycle_status` / `deployment.json` / `evidence/` 填。

## 入口一览

| 入口 | 说明 |
|---|---|
| `make status` / `just status` | 只读状态；`ARGS="--verify"` 跑验证；`ARGS="--verify --smoke"` 加合成演练 |
| `make check` / `just check` | 内圈全链（resume path → doctor → strict validate → project rules → code gate → 单测）；`CHANGE=<名>` 指定变更 |
| `make smoke` | 合成机制演练（写 `evidence/mechanism-smoke.json`） |
| `make lint` | 代码门（`verify_code_gate.py`） |
| `make perf CHANGE=<名>` | 若该变更有 `perf.json` 才测量，写 `evidence/perf.json` |
| `make acceptance CHANGE=<名>` | 验收条款↔测试映射 + rollback 校验 |
| `make signoff CHANGE=<名>` | 签核收据校验（含可选签名 `--signers/--identity`） |
| `make gates` / `just gates` | 跨栈门（读 `gates.json`，写 `evidence/gates.json`） |
| `python3 scripts/bootstrap_root.py --bundle … --dest …` | 新根：校验 bundle manifest/sha256 并解包 |
| `make workspace` / `just workspace` | 根目录布局检查（`verify_workspace.py`；约定见 `docs/templates/file-organization.md`） |

## 三层职责

- **内圈（自动、被 `make check` / `status --verify` 消费）**：`verify_resume_path.py`、`verify_code_gate.py`、`mechanism_smoke.py`、`evidence_state.py`、`capture_deployment.py`、`lifecycle_status.py`。
- **外圈（按需、手工触发但已接线）**：`verify_acceptance.py`、`verify_signoff.py`、`sign_receipt.py`、`verify_perf.py`、`run_gates.py`、`bootstrap_root.py`、`export_portable_bundle.py`。`lifecycle_status` 的 `closeout` 段给出当前变更的 acceptance / signoff 结果，以及 `perf.json`、`gates.json` 是否声明。
- **adapter（宿主相关）**：
  - `verify_project_rules.py`：走 Hermes 的真实 prompt loader；非 Hermes 宿主导入失败时返回 `NOT_RUN`（退出码 2）；规则标题与条数读根目录 `scaffold.json` 的 `project_rules`（缺省值为 `# 项目工程规范 · Agent 工作入口` / 6）。
  - `probe_bounded_handoff.py`：Hermes/NAS 专属（`<HERMES_HOME>`、固定镜像、docker + hermes 容器）。
  - `Makefile` 依赖 POSIX `sh`；Windows 用 `justfile`（同样需要 sh）或直接逐个调用脚本。

## 通用性边界

- 栈无关：OpenSpec 规格/变更、收据模型、验收/签核/性能/跨栈 gates、bundle。
- 宿主相关且已显式标注：Hermes prompt loader（可 `NOT_RUN`）、bounded Docker 探针（adapter）。
- 配置点：`scaffold.json`（项目规则标题/条数）；`ruff.toml`（Python 门禁规则集）。
