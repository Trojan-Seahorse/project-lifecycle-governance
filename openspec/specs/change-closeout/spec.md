# change-closeout Specification

## Purpose

为每个 OpenSpec 变更补齐可机检的收尾：验收条款到测试的映射、人类签核收据、以及可选的证据签名。

## Requirements

### Requirement: Acceptance mapping

每个变更 SHALL 在 change 目录提供 `acceptance.json`，覆盖 delta 规格中的全部 Scenario，且每个 clause 静态指向项目内 `tests.` 下有断言的 `test_*` 测试（不导入测试模块）；缺少 `rollback` 或映射不完整的校验 SHALL 返回 FAIL。`acceptance.json` MAY 含 `risk_triggers` 列表（枚举 `irreversible`、`release`、`security`、`external_cost`、`unknown`）；非法取值 SHALL 返回 FAIL。

#### Scenario: All scenarios are mapped
- **WHEN** 对某变更执行 `verify_acceptance.py --change <name>` 且 `acceptance.json` 覆盖全部 Scenario、测试静态有效、rollback 非空
- **THEN** 返回 PASS

#### Scenario: A scenario is unmapped or test is missing
- **WHEN** 任一 Scenario 未映射，或 clause 的 test 缺失、无断言、非 `test_*` 或越出项目根
- **THEN** 返回 FAIL 并列出问题

#### Scenario: Rollback is missing
- **WHEN** `acceptance.json` 的 `rollback` 为空
- **THEN** 返回 FAIL

#### Scenario: Invalid risk trigger value
- **WHEN** `acceptance.json` 的 `risk_triggers` 含枚举以外的值或不是列表
- **THEN** 返回 FAIL 并指出 risk_triggers 问题

#### Scenario: Acceptance record is a symlink outside the change
- **WHEN** `acceptance.json` 是指向变更目录之外的符号链接
- **THEN** `verify_acceptance.py` 与 `verify_signoff.py` 返回 `FAIL`

### Requirement: Signoff record

变更 SHALL 仅当 `acceptance.json` 的 `risk_triggers` 非空时要求 `signoff.json`：无 trigger 且无签核返回 `SKIP`；有 trigger 而无签核返回 `NOT_RUN`。存在签核时，只有决定为 `accept`、绑定证据摘要与当前项目内文件一致且为 PASS 才通过；`reject`、损坏或越界的 `acceptance.json`、证据路径符号链接越界与证据变化均返回 `FAIL`。

#### Scenario: No signoff yet
- **WHEN** `acceptance.json` 的 `risk_triggers` 为空且变更目录没有 `signoff.json`
- **THEN** `verify_signoff.py` 返回 `SKIP`（退出码 0）

#### Scenario: Risk trigger requires signoff
- **WHEN** `acceptance.json` 的 `risk_triggers` 非空但变更目录没有 `signoff.json`
- **THEN** `verify_signoff.py` 返回 `NOT_RUN`（退出码 2）

#### Scenario: Signed with fresh evidence
- **WHEN** `signoff.json` 绑定当前 evidence 摘要且决定为 accept
- **THEN** 返回 PASS

#### Scenario: Evidence changed after signoff
- **WHEN** 被绑定的 evidence 文件内容发生变化
- **THEN** 返回 FAIL

### Requirement: Receipt signatures

证据文件 SHALL 可用 ssh-keygen Ed25519（namespace `lifecycle-evidence`）签名并由 allowed_signers 校验；工具缺失时 SHALL 返回 BLOCKED。

#### Scenario: Sign and verify a receipt
- **WHEN** 用 `sign_receipt.py sign` 签名后以相同 key 的 allowed_signers 执行 `verify`
- **THEN** 返回 PASS

#### Scenario: Receipt tampered after signing
- **WHEN** 已签名证据在签名后被改动
- **THEN** 校验返回 FAIL

#### Scenario: ssh-keygen is unavailable
- **WHEN** 找不到 ssh-keygen
- **THEN** 返回 BLOCKED（退出码 2）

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

#### Scenario: Signature file is a symlink outside the project
- **WHEN** 签名文件 `.sig` 是指向项目根外的符号链接
- **THEN** 签名与验签均返回 `FAIL`，不跟随链接写入或读取

### Requirement: Unified closeout entry points

仓库 SHALL 在 `Makefile` 与 `justfile` 中提供 `acceptance`、`signoff`、`gates` 入口：前两者接受变更名参数并调用对应校验脚本，`gates` 调用 `run_gates.py`。

#### Scenario: Make and just expose closeout and gates targets
- **WHEN** 读取仓库根的 `Makefile` 与 `justfile`
- **THEN** 二者都定义 acceptance、signoff、gates 目标并指向 verify_acceptance.py / verify_signoff.py / run_gates.py
