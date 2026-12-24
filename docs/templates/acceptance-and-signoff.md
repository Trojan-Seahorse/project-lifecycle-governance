# 验收映射与签核（acceptance.json / signoff.json）

## acceptance.json（放在 change 目录内）

```json
{
  "schema_version": 1,
  "change": "<change-name>",
  "rollback": "回滚步骤（一句话或命令）",
  "risk_triggers": [],
  "clauses": [
    {"requirement": "Static code gate", "scenario": "Violation found",
     "test": "tests.test_lifecycle.CodeGateChecks.test_gate_fails_on_violation"}
  ]
}
```

规则：

- `clauses` 必须覆盖该 change 的 delta 规格里每个 `### Requirement` × `#### Scenario` 组合，且不引用不存在的 Scenario。
- `test` 必须是 `tests.` 下的测试标识（`tests.module.Class.test_*` 或 `tests.module.test_*`），由 `scripts/verify_acceptance.py --change <name>` 静态校验命名、断言与路径边界；校验不导入测试模块。
- `rollback` 必填：写清怎么撤回（命令/文件/步骤）。
- `risk_triggers` 可选，枚举 `irreversible` / `release` / `security` / `external_cost` / `unknown`；非空时必须有 `signoff.json`，为空时无需签核（`verify_signoff.py` 返回 `SKIP`，退出码 0）。

## signoff.json（放在 change 目录内，由人写）

```json
{
  "schema_version": 1,
  "change": "<change-name>",
  "decision": "accept",
  "reviewer": "<name>",
  "at": "2026-12-19T00:00:00Z",
  "acceptance": "acceptance.json",
  "evidence": {"evidence/code-gate.json": "<sha256>"},
  "residual_risks": ["未测：真实任务效果 / Windows"],
  "rollback": "见 acceptance.json rollback"
}
```

规则：

- 只有人能写 `decision`；`scripts/verify_signoff.py --change <name>` 校验结构、证据摘要仍然一致且为 PASS。
- 有 `risk_triggers` 而无签核 → `NOT_RUN`（退出码 2）；无 `risk_triggers` 且无签核 → `SKIP`（无需签核）。
- 签核后任何被绑定证据或源码变化 → `FAIL`（需重签）。
- 可选签名：`scripts/sign_receipt.py sign --file <path> --key <ssh-key>` 生成 `.sig`；`verify` 需 `--signers allowed_signers --identity <name>`。
