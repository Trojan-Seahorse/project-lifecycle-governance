# 全流程审核报告 · <项目名>

- 审核日期：<YYYY-MM-DD>
- 审核对象：<项目根 / 仓库路径>
- 审核范围：规则入口 → 规格/变更 → 实施 → 验证/门禁 → 证据/收据 → 交付状态 → 收尾 → 归档 → 可移植
- 阅读对象：项目负责人 / 评审人（不读 JSON 收据也能看懂）

> 填写规则（交付前删除本块）
> 1. 只填实测值；没跑过的写 `NOT_RUN`，不写“应该通过”。数字以命令输出为准，不抄旧值。
> 2. 证据写相对路径：`evidence/<名>.json`、`deployment.json`、`openspec/changes/archive/<名>/`。
> 3. 不宣称未测量的质量 / 成本 / 收益（token、费用、效率）。
> 4. 状态只用五态：`PASS` / `FAIL` / `BLOCKED` / `NOT_RUN` / `SKIP`。

## 0. 一句话结论

<这套流程在本项目是否自洽、可交付；未验证的部分是什么。>

## 1. 本项目的落地方式（3–5 行）

- 规格与变更：`openspec/specs/`（<N> 个主规格）、`openspec/changes/`（<N> 个在办）
- 入口：`make status` / `make check`（或 `just …`）
- 语言/栈：<...>；门禁：<...>

## 2. 审核方法与证据

| 方法 | 命令 / 来源 | 结果 |
|---|---|---|
| 实跑验证 | `make check`；`make status ARGS="--verify --smoke"` | <PASS/FAIL/…> |
| 规格一致性 | `openspec validate --all --strict --no-interactive` | <x/x> |
| 代码质量门 | `python3 scripts/verify_code_gate.py --root .` → `evidence/code-gate.json` | <...> |
| 单元测试 | `python3 -m unittest discover -s tests` | <N> 项 |
| 交付读回 | `deployment.json`；`lifecycle_status` 的 `delivery_status` | <...> |

复核命令：<把上面实际用的命令列出来>

## 3. 全流程逐环节状态

| 环节 | 事实正本 | 检查方式 | 状态 | 说明 |
|---|---|---|---|---|
| 规则与入口 | `AGENTS.md`、`START.md` | `verify_project_rules.py`（或宿主等价物） | <...> | <...> |
| 规格与变更 | `openspec/specs/*`、`changes/*` | `openspec validate --strict` | <...> | <...> |
| 任务 | `changes/<名>/tasks.md` | `verify_resume_path.py` | <...> | <...> |
| 验证与门禁 | `make check` / `just check` | 退出码 + `evidence/*.json` | <...> | <...> |
| 证据与收据 | `evidence/` | 摘要绑定 + 五态 | <...> | <...> |
| 交付状态 | `deployment.json` | 与当前收据重算比对 | <...> | <...> |
| 收尾 | `acceptance.json` / `signoff.json` / `perf.json` / `gates.json` | `make acceptance/signoff/perf/gates`；`status.closeout` | <...> | <...> |
| 归档 | `openspec/changes/archive/` | `--archived --strict` | <...> | <...> |
| 可移植 | `export_portable_bundle.py` / `bootstrap_root.py` | 清单 + 逐文件摘要 | <...> | <...> |
| 使用期真实效果 | 真实运行记录 | —（通常 `NOT_RUN`） | <...> | <...> |

**当前读数（`python3 scripts/lifecycle_status.py --root . --json`）**：`selection`=<>；`delivery_status`=<>；`business_adoption`=<>；`real_task_effectiveness`=<>；`token_saving`=<>；`cost_saving`=<>。

## 4. 审核发现与修复记录

| 编号 | 问题 | 级别 | 修复 | 依据（路径 / 测试） |
|---|---|---|---|---|
| <A-1> | <...> | <高/中/低> | <...> | <...> |

## 5. 仍未完成 / 未验证

- 使用期证据：<列出 `NOT_RUN` 的项及原因>
- 可选增强 / 已知限制：<...>

## 6. 审核结论

<通过/不通过；是否阻断；哪些只能在真实使用期验证。>

## 7. 术语速查（按需保留）

| 术语 | 白话 |
|---|---|
| 规格 / 变更 | ... |
| 收据 | ... |
| 五态 | PASS 通过 / FAIL 失败 / BLOCKED 环境阻塞 / NOT_RUN 没跑过 / SKIP 不适用 |
| 门禁 | ... |
| 验收映射 | ... |
| 签核 | ... |
