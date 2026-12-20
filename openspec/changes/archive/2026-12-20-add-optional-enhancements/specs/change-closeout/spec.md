# Spec Delta

## ADDED Requirements

### Requirement: Signoff signature verification

`signoff.json` 同目录存在 `signoff.json.sig` 时，`verify_signoff.py` SHALL 要求 `--signers <path>` 与 `--identity <name>` 并通过 `sign_receipt.py`（namespace `lifecycle-evidence`）验签：验签通过才 PASS；缺参数或验签失败 SHALL 返回 `FAIL`。没有 `.sig` 时行为不变。

#### Scenario: Signed signoff is verified
- **WHEN** `signoff.json` 已有 `.sig` 且以正确的 `--signers/--identity` 运行
- **THEN** 返回 PASS

#### Scenario: Signature present without signers
- **WHEN** 存在 `.sig` 但未提供 `--signers/--identity`
- **THEN** 返回 FAIL

#### Scenario: Signature does not verify
- **WHEN** `.sig` 存在但 identity 不匹配
- **THEN** 返回 FAIL
