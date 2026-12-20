# scaffold-config Specification

## Purpose

让项目规则加载检查的期望可由仓库配置，并在宿主缺少 Hermes prompt loader 时显式降级。

## Requirements

### Requirement: Configurable project rule expectations

`verify_project_rules.py` SHALL 从根目录可选的 `scaffold.json` 的 `project_rules.title` 与 `project_rules.rules` 读取期望（缺省 `# 项目工程规范 · Agent 工作入口` 与 6），并把存在的 `scaffold.json` 计入报告 `sources`；Hermes prompt loader 不可导入时 SHALL 返回 `NOT_RUN`（退出码 2）且不写 PASS 收据；可移植 bundle SHALL 包含 `scaffold.json`。

#### Scenario: Expectations are read from scaffold.json
- **WHEN** 根目录有 `scaffold.json` 自定义 `project_rules.title/rules`
- **THEN** `expectations(root)` 返回该值；无该文件时返回缺省值

#### Scenario: Hermes prompt loader is unavailable
- **WHEN** 运行 `verify_project_rules.py` 时 Hermes loader 导入失败
- **THEN** 输出 `result: NOT_RUN` 且退出码为 2

#### Scenario: Bundle carries scaffold.json
- **WHEN** 导出可移植 bundle
- **THEN** manifest 与打包文件包含 `scaffold.json`
