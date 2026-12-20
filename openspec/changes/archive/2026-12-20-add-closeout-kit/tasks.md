# Tasks

## 1. Closeout tooling

- [x] 1.1 新增 scripts/verify_acceptance.py（Scenario↔测试映射 + rollback）
- [x] 1.2 新增 scripts/verify_signoff.py（签核收据 + 证据摘要一致性）
- [x] 1.3 新增 scripts/sign_receipt.py（ssh-keygen Ed25519 签名/校验）

## 2. Templates and tests

- [x] 2.1 docs/templates：EARS 句式、ADR+设计 5 问、SSDF 一页清单、ASVS 使用说明、acceptance/signoff 模板
- [x] 2.2 tests: CloseoutChecks 5 项（映射/缺失测试/签核/签名/缺工具）
- [x] 2.3 本 change 的 acceptance.json 自证通过（9 个 Scenario → 5 个测试）

## 3. Delivery

- [x] 3.1 文档同步（START / standards-adoption）
- [x] 3.2 make check、make smoke、capture_deployment、严格校验、归档
