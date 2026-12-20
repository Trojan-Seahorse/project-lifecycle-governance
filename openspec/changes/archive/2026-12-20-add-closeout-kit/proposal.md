# Proposal

## Why

方案还缺收尾环节：验收条款与测试的对应（靠口头）、人工签核（无记录）、证据签名（无手段）、以及 EARS/ADR/SSDF/ASVS 的采用模板（仅在采用表里）。人工对不可逆风险负责要落成可审计的记录，而不是印象。

## What Changes

- 新增 `scripts/verify_acceptance.py`：校验 change 的 `acceptance.json` 覆盖 delta 规格全部 Scenario、每个 clause 指向存在的测试、且写明 rollback。
- 新增 `scripts/verify_signoff.py`：校验 change 目录 `signoff.json` 的结构、证据摘要是否与当前文件一致且为 PASS；无签核返回 NOT_RUN。
- 新增 `scripts/sign_receipt.py`：用 `ssh-keygen -Y`（Ed25519，namespace `lifecycle-evidence`）对证据文件签名与校验。
- 新增 `docs/templates/`：EARS 句式、ADR + 设计 5 问、SSDF 一页清单、ASVS 使用说明、acceptance/signoff 模板。
- 增加测试（CloseoutChecks 5 项）并在本 change 自身使用 acceptance.json 自证。

## Capabilities

### New Capabilities

- `change-closeout`: 变更收尾（验收映射、签核收据、证据签名）。

### Modified Capabilities

无。

## Impact

只影响本工作区脚本、测试、docs/templates 与 OpenSpec 记录；不改外部工具；ssh-keygen 缺失时签名返回 BLOCKED。
