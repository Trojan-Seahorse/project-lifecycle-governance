# 公有标准采用表（Standards Adoption）

- 日期：2026-12-19（检索时点，版本以该日为准）
- 范围：本工作区项目工程治理试点（全生命周期规范 + 本仓库门禁）
- 方法：轻量检索（web_search 发现 → 官方站/仓库页面核对标题与描述；web_extract 后端 SSL 失败，改用 curl 直接读取）
- 判定词：`ADOPT` 引为规范正本/落成门禁 · `ADAPT` 借用并本地化 · `REFERENCE` 仅参考未入门禁 · `IGNORE` 不适用
- 声明：本表是采用清单，不是合规认证声明；每条只引用外部文本，不复制其内容。

## 1. 生命周期与流程

| 能力 | 外部标准/库 | 版本·日期 | 判定 | 落地方式 |
|---|---|---|---|---|
| 软件生命周期过程 | ISO/IEC/IEEE 12207 | 12207:2026（2026-04 发布；前版 2017） | REFERENCE | 对照阶段划分（建设→运营→退役），不逐条合规 |
| 工程实践/代码评审 | Google Engineering Practices | 在线版（google.github.io/eng-practices） | REFERENCE | 评审原则引用，不引入门禁 |
| 变更规格框架 | OpenSpec | 2.4.1（openspec.dev） | ADOPT（在役） | `openspec/`、`openspec validate --strict`、归档合并 |

## 2. 需求、规格与决策记录

| 能力 | 外部标准/库 | 版本·日期 | 判定 | 落地方式 |
|---|---|---|---|---|
| 需求句式 | EARS（Easy Approach to Requirements Syntax） | Wikipedia 词条 / 原始 IEEE 文 | ADOPT | 新 Scenario 用 EARS（When/If/While/Where + Then）；现有 WHEN/THEN 即其子集 |
| SDD 工具包 | GitHub spec-kit | MIT；仓库创建 2025-08-21 | REFERENCE | 模板与流程对照（不替换 OpenSpec） |
| 架构决策记录 | ADR（adr.github.io） | 在线版 | ADOPT | `design.md` 的 Decisions 用 ADR 句式（Context/Decision/Consequences） |
| 架构描述 | arc42 + C4 | arc42 在线版 | REFERENCE | 架构文档骨架/画法备选 |

## 3. 代码质量与静态检查

| 能力 | 外部标准/库 | 版本·日期 | 判定 | 落地方式 |
|---|---|---|---|---|
| 代码风格 | Google Style Guides / PEP 8 | 在线版 | REFERENCE | 由 ruff 规则落地 |
| Lint/Format | Ruff（Astral） | 0.17.8（2026-12-17，已装 `<HERMES_HOME>/bin/ruff`） | ADOPT（已落地） | `make lint` + `make check`；`ruff.toml` 固定 E4/E7/E9/F 与 format（quote-style preserve）|
| 质量规则集 | SonarQube「Sonar Way」 | 在线版 | REFERENCE | 不引入服务端 |

## 4. 安全与供应链

| 能力 | 外部标准/库 | 版本·日期 | 判定 | 落地方式 |
|---|---|---|---|---|
| 安全开发流程 | NIST SSDF SP 800-218 | v1.1（2022-02） | ADAPT | 把 PO/PS/PW/RV 四组实践压成变更清单，不逐条认证 |
| 应用安全验证 | OWASP ASVS | 5.0.0（2025 发布） | REFERENCE | 仅面向 Web 的变更取相关章节 |
| 供应链分级 | SLSA | v1.2 | REFERENCE | 当前收据未签名，如实标为未达 SLSA 证明要求 |
| 证明格式 | in-toto Attestation Framework | 仓库在线版 | ADAPT | 我们的收据 = 简化版 attestation（无签名） |
| 仓库健康 | OpenSSF Scorecard | 在线版 | IGNORE | 本项目非 git 仓库，不适用 |

## 5. Agent 规则与公开技能库

| 能力 | 外部标准/库 | 版本·日期 | 判定 | 落地方式 |
|---|---|---|---|---|
| Agent 规则入口 | AGENTS.md（agents.md） | 在线版，>60k 开源项目使用 | ADOPT（在役） | 本仓库 `AGENTS.md` 即此约定 |
| 公开技能库 | anthropics/skills | GitHub | REFERENCE | 借鉴而非引入（技能需本地化） |
| 方法学技能集 | obra/superpowers | GitHub | REFERENCE | “结构化开发纪律”思路对照 |

## 6. 测试方法

| 方法 | 判定 | 落地方式 |
|---|---|---|
| TDD / 特征测试（golden master） | REFERENCE | 改动前先可复跑 |
| Property-based testing（Hypothesis） | REFERENCE | 解析/序列化类代码可选 |
| Mutation testing（mutmut / PIT） | REFERENCE | 评估测试有效性时用 |

## 7. 采用决策（本方案要落地的）

| 优先级 | 动作 | 依据 |
|---|---|---|
| P0（已完成）| 单测接进 `make check`（数量以实际命令输出为准）| 当前最大缺口，零成本 |
| P0（已完成）| 装 ruff（0.17.8）+ `make lint` 门禁 | 静态检查无任何现状 |
| P1（模板已落地）| `design.md` 的 Decisions 改 ADR 句式 + 设计 5 问（`docs/templates/adr-and-design-questions.md`） | ADR |
| P1（模板已落地）| 新 Scenario 用 EARS 句式（`docs/templates/ears-scenarios.md`）；保留 OpenSpec WHEN/THEN | EARS |
| P1（模板已落地）| SSDF 四组实践一页清单（`docs/templates/ssdf-checklist.md`，不认证） | NIST SP 800-218 v1.1 |
| P2（已落地 CLI）| 收据签名 `scripts/sign_receipt.py`（ssh-keygen Ed25519，namespace lifecycle-evidence） | SLSA v1.2 / in-toto |
| P2（说明已落地）| Web 变更时取 OWASP ASVS 5.0 相关条目（`docs/templates/asvs-web-note.md`） | OWASP ASVS 5.0.0 |

未列入上表的候选（如 Sonar 服务端、完整 SSDF/ASVS 认证）视为不采用，原因见各表判定。

## 8. 本地薄层（公开库没有、需要自己维护的）

- `lifecycle_status.py` 的 **IDLE / NEEDS_SELECTION / READY / ALL_DONE** 与 `tasks.md` 原行绑定；
- 证据收据的 **`sources: sha256` 失效机制**（in-toto 的简化版，未签名）；
- **Docker 断网 fixture-only Agent 演练**（Hermes 工具边界专用）；
- 可移植交付包（`export_portable_bundle.py`，固定清单、相对路径）。

## 9. 检索审计

- 查询：`GitHub spec-kit`、`AGENTS.md convention`、`EARS requirements syntax`、`NIST SSDF SP 800-218`、`SLSA supply chain levels`、`OWASP ASVS 5.0`、`in-toto attestation`、`OpenSSF Scorecard`、`obra/superpowers`、`anthropics/skills`、`ISO/IEC/IEEE 12207`、`Google Engineering Practices`、`ruff python linter`、`Sonar Way`、`arc42 C4`。
- 核对页面（curl 取标题/描述）：agents.md、github.com/github/spec-kit、csrc.nist.gov SP 800-218、slsa.dev（spec v1.2）、owasp.org ASVS（页内命中 5.0.0）、in-toto/attestation、scorecard.dev、github.com/obra/superpowers、github.com/anthropics/skills、arc42.org、docs.astral.sh/ruff、adr.github.io、google.github.io/eng-practices、openspec.dev（页内 2.4.1）、en.wikipedia.org ISO/IEC 12207（命中 12207:2026）、GitHub API astral-sh/ruff latest（0.17.8，2026-12-17）。
- 已补核（2026-12-20）：ISO/IEC 25010 为 **2023 版**（ISO/IEC 25010:2023，第 2 版，2023-11-15，9 项质量特性）；Sonar Way 规则数**没有单一数字**（随 SonarQube 版本与语言 profile 变化）→ 不作引用数字；Google Style Guides 存在于 google.github.io/styleguide。
- 限制：web_extract 后端 SSL 失败，以上核对仅为 http 标题/摘要级，未逐页细读全文；版本可能随时间变化。
