## Purpose

让工程流程试点的变更、验证证据和未生效部分可追溯，支持从新进程读回同一状态，并清楚区分工具接入是否可用、真实任务质量是否改善和完整使用成本是否降低。

## ADDED Requirements

### Requirement: Source and host identity
试点 SHALL 固定外部组件版本、来源、实际宿主与安装范围，不把 NAS 后端安装描述为 Windows 本地安装。

#### Scenario: Skills are installed
- **WHEN** 安装 OpenSpec 工作流
- **THEN** 在新进程中验证技能发现，记录 CLI 与宿主版本

### Requirement: Evidence boundaries
试点 SHALL 用真实命令结果表示验收，区分 PASS、FAIL、BLOCKED、NOT_RUN 与 SKIP，不将格式校验或任务勾选当功能验收。

#### Scenario: A specification is incomplete
- **WHEN** 新规格没有任何 Scenario
- **THEN** 严格校验返回非零退出码并保留错误

#### Scenario: A new capability is archived
- **WHEN** 变更被归档并合并为主规格
- **THEN** 主规格仍需严格校验且含有实际 Purpose

### Requirement: Partial activation is visible
试点 SHALL 明确记录安装扫描拒绝、自动规则写入拒绝及未完成的真实任务评估，不绕过拒绝、不声称自动化已生效。

#### Scenario: A plugin admission scan rejects installation
- **WHEN** 长任务插件得到 CAUTION 且安装被拒绝
- **THEN** 插件保持未安装，阻塞原因保留到部署清单

### Requirement: Portable records
试点 SHALL 保存普通文件形式的规格、变更、命令证据和撤回步骤，使新进程可从磁盘恢复状态。

#### Scenario: The command process ends
- **WHEN** 新进程重新读取项目根、规格与归档
- **THEN** 能查询同一记录且不依赖上一进程内存

### Requirement: Outcome measurement
试点 SHALL 仅根据真实调用记录评价总 token 和费用，并记录失败、重试、缓存与子代理成本；缺失字段留空。

#### Scenario: No real task cost is available
- **WHEN** 只有安装与机制夹具结果
- **THEN** 不报告节省比例或普遍质量提升
