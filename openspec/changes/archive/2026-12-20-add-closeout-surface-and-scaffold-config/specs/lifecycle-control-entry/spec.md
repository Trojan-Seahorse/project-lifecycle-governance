# Spec Delta

## ADDED Requirements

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
