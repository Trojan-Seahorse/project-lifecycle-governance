# Proposal

## Why

上一轮把「人工签核」做成每个变更都要做的步骤（`verify_signoff` 无签核即 NOT_RUN），把人拉回底层流程，违背"人只做功能评审与不可逆风险接受"的目标。同时「Docker 探针单独授权」「装工具先确认」属于多余的人工审批。

## What Changes

- `acceptance.json` 增可选字段 `risk_triggers`（枚举 irreversible / release / security / external_cost / unknown）；`verify_acceptance.py` 校验其取值。
- `verify_signoff.py` 改为风险触发：无 `risk_triggers` 且无 signoff → `SKIP`（退出 0）；有 trigger 无 signoff → `NOT_RUN`（退出 2）；有签核仍按原规则校验。
- `docs/templates/acceptance-and-signoff.md` 增 `risk_triggers` 与 SKIP 语义。
- 去掉 `PORTABLE.md`、skill、bootstrap-checklist 中「探针单独授权」表述，改为固定命令 + 收据。
- 新增 `docs/templates/tooling-install.md`：openspec 2.4.1（npm integrity）与 ruff 0.17.8（sha256）的固定安装剧本。

## Capabilities

### Modified Capabilities

- `change-closeout`: Acceptance mapping 增 risk_triggers 校验；Signoff record 改为风险触发与 SKIP。

## Impact

本工作区脚本、测试、文档模板与 skill 文本；不新增外部依赖。
