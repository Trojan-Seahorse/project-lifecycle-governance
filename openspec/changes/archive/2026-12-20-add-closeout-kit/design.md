# Design

## Context

目前 `make check` 覆盖规格、规则、静态门禁与单测；`evidence/*.json` 绑定 sources 摘要；但「这条需求由哪个测试证明」「谁在什么证据下签的字」「证据能不能防改写」三件事没有落点。

## Goals / Non-Goals

Goals：让验收映射可机检、让签核可审计且随证据失效、给证据一个可选的 Ed25519 签名。
Non-Goals：不替代人工判断；不自动生成签核（必须人写）；不把签名当作正确性证明；不做 PKI/密钥托管。

## Decisions

1. **acceptance.json 放在 change 目录**（随归档移动）。`verify_acceptance.py --root --change`：解析 `specs/**/*.md` 的 `### Requirement:` 与 `#### Scenario:`，要求每个 Scenario 至少被一个 clause 覆盖且 clause 不引用未知 Scenario；`test` 字段须可导入并可调用；`rollback` 非空。
2. **signoff.json 放在 change 目录**：`decision ∈ {accept, reject}`、`reviewer`、`evidence: {path: sha256}`、`residual_risks`、`rollback`、`acceptance` 指向同目录的 acceptance.json。`verify_signoff.py` 逐条核对 evidence 文件摘要与 `result == PASS`；缺文件 → NOT_RUN（exit 2）；不一致 → FAIL（exit 1）。
3. **签名**：`sign_receipt.py sign --file --key` 调 `ssh-keygen -Y sign -n lifecycle-evidence` 生成 `<file>.sig`；`verify --signers --identity` 调 `ssh-keygen -Y verify`；ssh-keygen 缺失 → BLOCKED（exit 2）。
4. **模板**：docs/templates 下 5 份（EARS、ADR+5问、SSDF、ASVS、acceptance/signoff），均为参考文档，不带门禁。
5. **本 change 自己示范**：写 `acceptance.json` 把本 change 的 9 个 Scenario 映射到 `CloseoutChecks` 的 5 个测试；`verify_acceptance.py --change add-closeout-kit` 必须 PASS。

## Risks / Trade-offs

- 测试 id 是字符串，重命名测试会让映射失效（提示 FAIL 而不是静默）→ 可接受，需同步更新。
- 签核/签名流程依赖人愿意写 signoff；没有 signoff 时校验为 NOT_RUN（诚实）。
- `verify_acceptance` 只验证映射与存在性，不代替运行（运行由 `make check`/`--verify` 的单测负责）。

## Migration Plan

新增脚本与模板 → 加测试 → 本 change 的 acceptance.json 通过 → `make check`、严格校验、归档。
