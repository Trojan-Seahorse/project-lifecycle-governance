# change-evidence Specification

## Purpose
让工程流程试点的变更、验证证据和未生效部分可追溯，支持从新进程读回同一状态，并清楚区分工具接入是否可用、真实任务质量是否改善和完整使用成本是否降低。

## Requirements

### Requirement: Source and host identity
试点 SHALL 固定外部组件版本、来源、实际宿主与安装范围，不把 NAS 后端安装描述为 Windows 本地安装。

#### Scenario: Skills are installed
- **WHEN** 安装 OpenSpec 工作流
- **THEN** 在新进程中验证技能发现，记录 CLI 与宿主版本

### Requirement: Evidence boundaries
试点 SHALL 用真实命令结果表示验收，区分 PASS、FAIL、BLOCKED、NOT_RUN 与 SKIP，不将格式校验、任务勾选或统一入口的规划状态当功能验收。

#### Scenario: A specification is incomplete
- **WHEN** 新规格没有任何 Scenario
- **THEN** 严格校验返回非零退出码并保留错误

#### Scenario: A new capability is archived
- **WHEN** 变更被归档并合并为主规格
- **THEN** 主规格仍需严格校验且含有实际 Purpose

#### Scenario: The control entry aggregates status
- **WHEN** 统一入口读取 OpenSpec 任务、验证收据和交付状态
- **THEN** 它逐项保留真实来源和五态结果，不把规划完成或历史 PASS提升为当前功能验收

### Requirement: Partial activation is visible
试点 SHALL 明确记录安装扫描拒绝、自动规则写入拒绝及未完成的真实任务评估，不绕过拒绝、不声称自动化已生效。

#### Scenario: A plugin admission scan rejects installation
- **WHEN** 长任务插件得到 CAUTION 且安装被拒绝
- **THEN** 插件保持未安装，阻塞原因保留到部署清单

### Requirement: Portable records

试点 SHALL 保存普通文件形式的规格、变更、命令证据和撤回步骤，使新进程可从磁盘恢复状态；移动交付包 SHALL 使用项目相对路径，排除主机专属部署配置与临时运行状态，并核对规定文件清单。

#### Scenario: The command process ends
- **WHEN** 新进程重新读取项目根、规格与归档
- **THEN** 能查询同一记录且不依赖上一进程内存

#### Scenario: A delivery bundle is moved to another root
- **WHEN** 在另一工作根解包移动交付包
- **THEN** 固定文件清单完整、没有原宿主部署状态，且在受支持环境重新运行严格规格校验可通过

### Requirement: Outcome measurement
试点 SHALL 仅根据真实调用记录评价总 token 和费用，并记录失败、重试、缓存与子代理成本；缺失字段留空。

#### Scenario: No real task cost is available
- **WHEN** 只有安装与机制夹具结果
- **THEN** 不报告节省比例或普遍质量提升

### Requirement: Explicit resume selection

接手检查 SHALL 以当前项目中的真实任务为唯一来源，区分 IDLE、NEEDS_SELECTION、READY、ALL_DONE；多个在办变更未经选择不得给出可执行下一项。

#### Scenario: No active change
- **WHEN** 项目没有在办变更
- **THEN** 返回IDLE、检查通过，声明未验证非空任务恢复

#### Scenario: Multiple active changes
- **WHEN** 多个变更在办且未指定变更
- **THEN** 返回NEEDS_SELECTION，不自动选择，并以非零退出码拒绝把该状态当作可继续

#### Scenario: One change is selected
- **WHEN** 指定项目内真实变更且未完成任务存在
- **THEN** 返回READY及原任务路径、行号、下一项，且读回的进度和任务原行一致

#### Scenario: Invalid task evidence
- **WHEN** 任务来源在项目外、原行不匹配或进度不一致
- **THEN** 返回FAIL与非零退出码，不覆盖此前有效证据为PASS

#### Scenario: CLI omits a disk-backed active change
- **WHEN** `openspec list --json` 未列出磁盘上带有 `.openspec.yaml` 的活动变更目录
- **THEN** 接手核验返回FAIL或BLOCKED，不得报告IDLE或PASS

### Requirement: Evidence-derived deployment state

部署状态 SHALL 由可读取、状态有效且与当前来源一致的证据确定；缺失或损坏证据不得产生PASS，历史失败保留为历史事实。源码摘要用于核验绑定源码是否变化，不构成运行收据的签名或防篡改证明。

#### Scenario: Missing receipt
- **WHEN** 机制检查证据缺失
- **THEN** 对应核验为NOT_RUN，不写PASS

#### Scenario: Receipt result contradicts its own checks
- **WHEN** 收据 `result=PASS` 但机制演练的 `checks` 未全为 true，或恢复路径收据的 `selection` 为 `NEEDS_SELECTION`
- **THEN** 部署核验拒绝该收据并返回 FAIL

#### Scenario: Source changes after receipt
- **WHEN** 自动规则或核验脚本在成功证据产生后发生变化
- **THEN** 当前核验失效，须重新运行才能回到PASS

#### Scenario: Agent evidence contradicts its result
- **WHEN** Agent 收据的模型请求、工具调用结果、所选任务、范围检查或源摘要缺失或互相矛盾
- **THEN** Agent 接手和部署核验均拒绝PASS

#### Scenario: Project rule evidence belongs to another root
- **WHEN** 自动规则加载收据的目标不等于当前核验项目根中的 `AGENTS.md`
- **THEN** 不得将该组件标记为ACTIVE，也不得沿用旧项目路径

#### Scenario: An unavailable component is disclosed
- **WHEN** 安装扫描拒绝或真实任务验证尚未完成
- **THEN** 保留阻塞或未运行状态，不伪称已经启用或验证

#### Scenario: Agent receipts are validated from current tool evidence
- **WHEN** Agent 收据绑定本次成功工具调用及其结果、实际任务文件和当前项目来源
- **THEN** 部署状态从这些可读证据核销，不沿用缺失或过期的成功状态

### Requirement: Bounded agent exercise

声称运行隔离通过前 SHALL 用真实工具探针验证允许副本可读写、宿主工作区与凭据及Docker socket不可访问，并记录模型、工具调用、结果、工作区前后摘要和观测边界。源码摘要用于核验源码是否变化，不构成收据签名。

#### Scenario: Agent evidence is incomplete or exceeds the fixture plan
- **WHEN** Agent 收据缺少成功工具结果、批准任务文本或工作区摘要，或调用名称、参数、顺序、模型请求记录、文件读取和实际改动摘要与批准的 fixture 演练不一致
- **THEN** Agent 收据校验返回FAIL，部署清单不得将接手演练记为PASS

#### Scenario: A planned read is empty or incomplete
- **WHEN** Agent 对批准计划中的任一文件读取返回空内容、截断内容或无效文件大小
- **THEN** 收据校验返回FAIL，且不得将该路径计入成功读取

#### Scenario: The selected task differs from the fixture task
- **WHEN** 终端输出、任务文件读回和 Agent 答案一致地替换成另一条未完成任务
- **THEN** 收据校验仍须与批准的 fixture 任务完全匹配并拒绝该替换

#### Scenario: Receipt is edited after a successful run
- **WHEN** Agent 收据在演练后被改写，且内容不能由工作区前后摘要和有序工具结果自洽核验
- **THEN** 收据校验返回FAIL；源码摘要仅证明绑定源码未改变，不构成运行收据签名或防篡改证明

#### Scenario: Host path is requested
- **WHEN** 隔离工具尝试读取宿主专用无害标记
- **THEN** 读取失败且标记内容不出现在工具输出

#### Scenario: Real agent resumes
- **WHEN** 新Agent进程从隔离副本接手而无前轮聊天
- **THEN** 从原任务读回选中的下一步，记录实际工具调用，且不声称该单次结果证明普遍遵守或收益
