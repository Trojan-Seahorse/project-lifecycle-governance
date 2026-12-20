# Proposal

## Why

自动项目入口已启用，但长任务恢复尚未接入。先复核外部候选的安装许可和日常恢复操作，避免因扫描警告就草率否决，也避免把单元测试通过误当作采用条件。

## What Changes

- 复核 Planning with Files 固定 3.32.1 的三条扫描命中及原版安装资产。
- 在独立测试环境跑全部三组 Hermes adapter 测试，并用真实 Hermes cwd/profile API 做跨进程、计划编辑、多会话和空项目对照。
- 把可运行能力、文档与实现不一致、剩余风险和限域采用条件写成可审阅结论。
- 保留现有 OpenSpec/AGENTS 接入；未通过采用条件的插件不启用，不改上游代码或安装扫描器。

## Capabilities

### New Capabilities

无。本次为外部工具验证与接入决策，不引入新的项目行为规格，使用 skip_specs。

### Modified Capabilities

无；沿用 change-evidence 中的证据边界要求。

## Impact

仅在项目工程规范工作区和 <HERMES_HOME>/tools/project-lifecycle 的隔离测试路径产出资料，不修改其它项目、长期记忆或插件启用配置。执行是本轮用户“继续”所授权的现有落地工作的延续。
