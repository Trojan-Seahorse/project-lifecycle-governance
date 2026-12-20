# Proposal

## Why

实际项目暴露出状态恢复、验证结论、交付核销与流程成本的问题。先在本研究工作区接入可验证的外部组件，建立可撤回试点，避免把一次机制检查当成成效证明。

## What Changes

- 固定 OpenSpec 2.4.1，增加可发现的 core + verify 技能和关闭遥测的本机入口。
- 建立普通项目入口、事实边界、试点协议、真实证据、升级与撤回记录。
- 运行离线机制夹具，核验无效规格、任务状态、最终文件和归档。
- 如实记录自动规则写入和长任务钩子安装受阻；不绕过保护，不宣称自动化已生效。

## Capabilities

### New Capabilities

- `change-evidence`: 用外部变更规格和真实命令结果表达工作状态，区分机制验收与效果评估。

### Modified Capabilities

无既有行为规格。

## Impact

只接入本工作区与 NAS 当前 Hermes profile 的 OpenSpec 工具。既有业务项目、生产数据库、Windows 本地后端均不修改。本轮不创建新的常驻服务、cron、全量扫描或自建任务框架。
