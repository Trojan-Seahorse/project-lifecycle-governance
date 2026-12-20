# Spec Delta

## MODIFIED Requirements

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
