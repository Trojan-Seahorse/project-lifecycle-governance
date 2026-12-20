# Design

## Context

当前项目把入口、任务、验证和证据分散在 `START.md`、`AGENTS.md`、OpenSpec CLI、Makefile 及 `scripts/` 中。既有 `verify_resume_path.py` 能严格读取任务正本，`evidence_state.py` 能保守读取收据，但没有统一输出层；部分旧脚本还带有固定根或历史来源，不能直接当作当前总状态。

## Goals / Non-Goals

**Goals:**

- 建立薄控制平面，让一个只读命令汇总真实来源并显示下一步。
- 保持 OpenSpec `tasks.md`、证据文件和命令结果各自为事实正本。
- 在项目根迁移、多个变更、缺失证据、来源变化和验证阻塞时失败关闭。
- 让输出既适合人读，也适合新进程和自动化读回。

**Non-Goals:**

- 不替代 OpenSpec，不生成 `task_plan.md`、第二份任务账本或新的审批系统。
- 默认不运行会写证据的 `make smoke`，不自动勾选任务、修复、同步规格或归档。
- 不把 `START.md`、部署清单或历史报告当成实时验证结果。
- 不接入 <试点项目>、Windows Desktop、真实业务项目、凭据、Docker socket 或外部网络服务。

## Decisions

1. **入口与命令**：新增 `scripts/lifecycle_status.py`，支持 `--root`、`--change`、`--json`、`--verify`、`--smoke`、`--receipt`、`--read-receipt`；Makefile 提供 `status` 目标。默认从脚本所在项目根发现，不允许静默回退到硬编码绝对路径。
2. **状态来源**：先运行 `openspec list --json`，核对返回根；再对每个活动变更读取 `openspec instructions apply --change ... --json`，核对任务数量、任务行、进度和下一项。`START.md`/`AGENTS.md`只作为入口与约束来源展示，不替代 CLI 状态。
3. **总状态**：无变更为 `IDLE`；多变更未选择为 `NEEDS_SELECTION`；选中且有剩余任务为 `READY`；选中且全部任务完成为 `ALL_DONE`。任何根、路径、任务行或进度矛盾都返回 `FAIL`；不能访问所需依赖返回 `BLOCKED`。
4. **生命周期映射**：项目全生命周期阶段从 `START.md` 的明确字段读取，字段缺失即 `BLOCKED`；变更内阶段另行显示。把 `READY` 映射为“实施/接手待继续”，把 `ALL_DONE` 映射为“待验证或待归档”，只有实际验证和交付读回都通过才允许报告“候选变更完成”。总控不自行宣布业务采用、运营效果或收益。
5. **验证路由**：默认只展示可执行命令和历史证据的当前绑定状态；`--verify` 才按明确顺序调用 `openspec doctor`、严格校验和规则加载检查；规则加载核验提供 `--no-write`，不会改写证据。`--smoke` 才调用会写证据的 `make smoke`。
6. **收据**：可选运行收据只写项目根内的 `evidence/`，包含 run_id、时间、根、选中变更、命令、退出码、五态结果、来源摘要、验证清单和限制。读取收据时复用 `evidence_state.py` 的五态与源哈希检查，并额外核对根、选择和当前源集合；来源变化使旧 PASS 失效。
7. **退出码**：`0` 表示当前状态可解释且没有失败/阻塞；`1` 表示来源、结构或收据失败；`2` 表示需要选择、缺证或被依赖阻塞。退出码不能替代 JSON 中的五态状态。
8. **测试方式**：用临时项目夹具验证 IDLE、NEEDS_SELECTION、READY、ALL_DONE、未知变更、任务/进度冲突、根越界、收据选择/根绑定和来源变化；用当前项目新进程读回实际状态。测试只验证确定性控制平面，不宣称模型遵守或真实任务收益。

替代方案是直接把所有检查合并到 Makefile，放弃。这样会把命令编排、状态语义和任务来源混在 shell 中，也无法被其他新进程稳定复用；因此保留 Python 控制平面，Makefile 只做薄入口。

## Risks / Trade-offs

- [Risk] 总控输出被误当成审批 → 分开规划、验证、交付和业务状态，文档明确 `PASS` 的范围。
- [Risk] OpenSpec CLI 版本变化 → 保留原始 JSON 摘要和失败信息；字段不兼容时返回 `FAIL`，不猜测。
- [Risk] 旧收据来源已失效 → 每次读取重新核对来源摘要，失效结果回落为 `FAIL`/`NOT_RUN`。
- [Risk] Makefile 调用改变当前工作区 → 默认 `status` 只读；主动验证显式命令单独执行并记录副作用。
- [Risk] 多活动变更自动选错 → 未指定时固定返回 `NEEDS_SELECTION`。

## Migration Plan

先实现夹具和控制脚本，再接入 `make status`；随后更新 `START.md`、部署和撤回说明。新进程在当前工作区执行 `make status ARGS="--json"` 或脚本等价命令核对输出。回滚时移除 Makefile 目标和脚本入口即可，OpenSpec 原任务、规格、证据和底层命令保持可读；不删除旧证据。

## Open Questions

无。模型遵守、真实任务质量、业务采用和成本收益属于本项目之外的复评问题，保留 `NOT_RUN`。
