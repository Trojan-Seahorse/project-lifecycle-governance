# Proposal

## Why

当前项目有 `START.md`、`AGENTS.md`、OpenSpec、Makefile 和证据脚本多个入口，但没有一个总入口把项目阶段、在办变更、验证结果、阻塞项和下一步统一呈现。接手者容易把规划完成、任务勾选或历史证据误当成实施完成；现在需要一个只读控制平面，把各组件连接起来，同时继续保持每类事实只有一个正本。

## What Changes

- 增加项目级生命周期控制入口，推荐命令为 `make status`，底层提供可移植的 `scripts/lifecycle_status.py`。
- 从真实项目根、`START.md`、`AGENTS.md`、OpenSpec CLI 和现有证据收集当前状态，不复制任务清单或另建计划账本。
- 支持无活动变更、多活动变更、指定变更、全部完成、来源失效和验证受阻等状态，并使用 `IDLE`、`NEEDS_SELECTION`、`READY`、`ALL_DONE` 及五态验证结果。
- 提供只读人类摘要和结构化 JSON；主动验证、smoke、归档和写证据仍由原有显式命令负责。
- 保存控制平面运行收据时，绑定项目内来源摘要和限制条件；缺失、损坏或来源变化不能恢复成 PASS。
- 更新项目接手说明、Makefile、部署/撤回说明和测试；不安装 Planning with Files，不修改默认 Hermes profile，不接入业务项目。

## Capabilities

### New Capabilities

- `lifecycle-control-entry`: 提供项目全生命周期的统一只读接手、状态聚合、阶段路由和验证边界入口。

### Modified Capabilities

- `change-evidence`: 扩展证据状态与统一入口的关系，明确总控只能汇总真实来源，不能把规划状态或历史收据提升为当前完成。

## Impact

- 影响 `<project-root>` 内的控制脚本、Makefile、START/部署/撤回说明、测试和 OpenSpec 规格。
- 复用现有 `verify_resume_path.py`、`evidence_state.py`、`verify_project_rules.py` 和 OpenSpec CLI；不改变这些组件的事实正本。
- 当前活动变更 `harden-lifecycle-verification` 作为独立前置工作保留；本变更不修改其任务，不在本变更中归档它。
- 不读取凭据，不访问 Docker socket，不写入 <试点项目> 或其它业务项目；真实任务质量、成本和 token 收益继续保持 `NOT_RUN`。
