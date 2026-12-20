# EARS 句式（需求验收写法）

来源：EARS（Easy Approach to Requirements Syntax）· 与 OpenSpec Scenario（WHEN/THEN）对齐使用。

| 句式 | 模板 | 例 |
|---|---|---|
| 事件驱动 | When <trigger>, the system SHALL <response> | When 变更归档并合并主规格, 主规格 SHALL 仍通过严格校验 |
| 状态驱动 | While <state>, the system SHALL <response> | While 存在在办变更, `make status` SHALL 报告下一项 |
| 条件驱动 | If <condition>, the system SHALL <response> | If ruff 版本不符, 门禁 SHALL 返回 BLOCKED |
| 可选特性 | Where <feature>, the system SHALL <response> | Where 目标是 Web 根, 变更 SHALL 取 ASVS 相关条目 |
| 无处不在 | The system SHALL <response> | 收据 SHALL 绑定 sources sha256 |

写法约定：

- 一条 Scenario 只写一个 WHEN / THEN；THEN 用可观察的结果（状态、退出码、文件字段），不用“正确”“合理”。
- 可测试性检查：看到 THEN 就能写出一条断言或一条命令。
- 旧规格的 `- **WHEN** … / - **THEN** …` 保持原样；新增 Scenario 用本表句式。
