# Design

## Context

`change-closeout` 上一版要求签核否则 NOT_RUN，且 SKILL/PORTABLE 写有"探针单独授权"等人工审批。按用户目标「人最多只参与功能评审」，人工只保留：功能验收标准、不可逆风险接受、优先级选择、业务采用、全局安全底线。

## Decisions

1. **风险触发**：`acceptance.json` 增 `risk_triggers`（列表；枚举 `irreversible|release|security|external_cost|unknown`）；缺省为空。
   - 无 trigger 且无 signoff → `SKIP`（退出 0）。
   - 有 trigger 且无 signoff → `NOT_RUN`（退出 2）。
   - 有 signoff 仍按原规则（decision/reviewer/acceptance/rollback/residual_risks/evidence 摘要与 PASS）校验。
2. **校验**：`verify_acceptance.py` 校验 `risk_triggers` 取值，非法 → FAIL。
3. **探针**：从 skill/PORTABLE/bootstrap 删除"单独授权"表述；改为固定命令说明（探针脚本自带固定镜像、断网、root 必须在 <HERMES_HOME> 的护栏），收据即证据。
4. **工具安装**：`docs/templates/tooling-install.md` 写固定命令 + openspec npm integrity（sha512-…）与 ruff 0.17.8 sha256（fdd7fac9…）。
5. **保留**：验收标准、条件签核、NEEDS_SELECTION、business_adoption、破坏性操作确认不动。

## Risks

- `risk_triggers` 由变更作者（agent）填，可能漏填 → 默认规则：只要变更触及持久数据/外部接口/发布/安全，必须在 acceptance.json 写 trigger；`design.md` 检查可复核。
- SKIP 退出 0，可能被误读为"签核通过" → 输出 JSON 带 `result: SKIP` 与原因，不写 PASS。
