# lifecycle-control-entry Specification

## Purpose
统一项目全生命周期的接手、状态汇总、阶段路由和验证边界，让新进程能够从项目文件恢复当前事实，并把 OpenSpec、证据与交付状态清楚分开。

## Requirements

### Requirement: Unified read-only entry
统一入口 SHALL 从当前项目根读取真实规则、OpenSpec 状态和显式证据，输出项目全生命周期阶段、变更选择、下一步及限制条件；项目阶段仅从 `START.md` 的显式阶段字段读取，缺失则返回 `BLOCKED`，且默认不得写入项目文件。

#### Scenario: One active change is ready
- **WHEN** 当前根存在一个在办变更，OpenSpec 任务和入口来源一致，且仍有未完成任务
- **THEN** 入口返回 `READY`、变更名、原任务来源、下一项任务和下一步命令

#### Scenario: No active change
- **WHEN** OpenSpec 当前根没有在办变更
- **THEN** 入口返回 `IDLE`，明确没有可接手的变更，不创建第二份任务清单

#### Scenario: Multiple active changes without selection
- **WHEN** 当前根有多个在办变更且调用者没有指定变更
- **THEN** 入口返回 `NEEDS_SELECTION` 和非零退出码，不自动选择任何变更

### Requirement: Conservative status aggregation

统一入口 SHALL 将项目生命周期阶段、变更任务状态、验证结果和交付状态分开汇总；只查询而未执行验证时总结果为 `NOT_RUN`，环境依赖阻止为 `BLOCKED`，实际失败为 `FAIL`，不得用历史收据或任务勾选生成当前 `PASS`。`delivery_status` SHALL 仅当 `deployment.json` 与当前收据重算结果一致且全部核验项为 `PASS` 时为 `PASS`，否则为 `NOT_RUN` 或 `FAIL`。

#### Scenario: Planning is complete but tasks remain
- **WHEN** OpenSpec 报告规划产物齐全，但原任务仍有未完成项
- **THEN** 入口不得返回 `ALL_DONE`，并显示剩余任务和当前实施阶段

#### Scenario: Evidence is missing or stale
- **WHEN** 所需证据缺失、损坏或其绑定来源摘要与当前文件不一致
- **THEN** 对应验证返回 `NOT_RUN` 或 `FAIL`，总状态不得被其它成功步骤覆盖为 `PASS`

#### Scenario: A verification command is blocked
- **WHEN** 验证命令因缺少接口、依赖或授权而不能运行
- **THEN** 对应验证返回 `BLOCKED`，记录原因和范围，不伪造成功

#### Scenario: Deployment manifest disagrees with current receipts
- **WHEN** `deployment.json` 的 `verification` 与当前收据重算结果不一致，或任一核验项不是 `PASS`
- **THEN** `delivery_status` 为 `FAIL` 或 `NOT_RUN`，不得沿用历史 `PASS`

### Requirement: Explicit component routing

统一入口 SHALL 将接手、规格检查、机制演练、证据读取和交付读回路由到各自现有事实来源，并展示每一步的来源、命令、退出码和结果；任何写入型机制演练都必须显式请求。显式 `--verify` SHALL 同时运行 `code_gate`（不写证据）与单元测试，并在汇总 `PASS` 时包含这两项。

#### Scenario: Inspect current handoff
- **WHEN** 调用者请求当前项目接手状态
- **THEN** 入口读取 OpenSpec list/apply、项目规则和 START 入口，并返回可复核的来源路径

#### Scenario: Run active verification separately
- **WHEN** 调用者明确请求规格检查或机制演练
- **THEN** 入口调用对应的显式验证命令，并将实际退出码保留在结果中；默认状态查询不自动触发会写证据的演练，验证通过须所有必需项 PASS

#### Scenario: Static gate or unit tests fail during verify
- **WHEN** `--verify` 运行中 `code_gate` 或 `unit_tests` 返回非零
- **THEN** 对应项为 `FAIL`，汇总 `result` 为 `FAIL` 且退出码非零

### Requirement: Bounded records and portability
统一入口 SHALL 将可选运行收据限制在项目根内，绑定来源摘要、时间、选中变更和限制条件，并拒绝越界路径、变更根迁移和损坏收据。

#### Scenario: Project root is moved
- **WHEN** 入口发现 OpenSpec 返回根与调用根不一致，或来源路径解析后越界
- **THEN** 入口返回 `FAIL` 或 `BLOCKED`，不静默切换到宿主绝对路径

#### Scenario: Fresh process reads the entry
- **WHEN** 新进程在同一项目根执行默认状态命令
- **THEN** 能从普通项目文件恢复相同的变更选择、任务进度、验证边界和限制条件

### Requirement: No false lifecycle completion
统一入口 SHALL 把项目阶段完成与产品运营、业务批准、真实效果和成本收益分开，不因结构检查或归档动作自动声明业务采用或运行成功。

#### Scenario: Archived change is inspected
- **WHEN** 变更已归档但没有真实运行效果或业务批准证据
- **THEN** 入口显示归档事实，并将业务效果、批准真实性和成本收益保留为 `NOT_RUN`

### Requirement: Closeout summary and NOT_RUN mapping

统一入口 SHALL 为选中的在办变更输出 `closeout` 汇总（`acceptance`、`signoff`、`acceptance_file`、`perf_declared`、`gates_declared`）；没有在办变更时 `closeout` SHALL 为 null。`--verify` 中退出码为 2 且 stdout JSON `result` 为 `NOT_RUN` 的检查项 SHALL 记为 `NOT_RUN` 而不是 `FAIL`。入口的 `sources` SHALL 绑定 closeout 依赖的 `scripts/verify_acceptance.py`、`scripts/verify_signoff.py`、`scripts/change_lookup.py`。

#### Scenario: Closeout summary is exposed for the selected change
- **WHEN** 当前根有在办变更并调用默认查询
- **THEN** 输出含 `closeout` 对象（acceptance、signoff、acceptance_file、perf_declared、gates_declared）且 sources 列出 closeout 依赖脚本

#### Scenario: Idle root has no closeout summary
- **WHEN** 当前根没有在办变更
- **THEN** 输出的 `closeout` 为 null

#### Scenario: Verify command reports NOT_RUN with exit code two
- **WHEN** `--verify` 中某检查项以退出码 2 结束且其 JSON `result` 为 `NOT_RUN`
- **THEN** 该项状态记为 `NOT_RUN`，总结果不得为 `PASS`
