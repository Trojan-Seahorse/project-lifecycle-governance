# NIST SSDF SP 800-218 v1.1 一页清单（不认证）

按 SSDF 四组实践映射到本工作区已有门禁：

| SSDF 组 | 要求（摘要） | 本工作区落点 |
|---|---|---|
| PO（Prepare the Organization） | 定义安全要求、角色、流程 | `AGENTS.md` 规则；`START.md` 阶段；`openspec/specs` |
| PS（Protect the Software） | 保护代码与凭据、访问控制 | 无凭据入库；`evidence/` 只读；`HERMES_WRITE_SAFE_ROOT` |
| PW（Produce Well-Secured Software） | 设计/编码/构建的安全实践 | 变更规格 + 设计评审 + code_gate（ruff）+ 单测 + 评审 |
| RV（Respond to Vulnerabilities） | 发现、跟踪、修复漏洞 | 失败证据保留（`historical_failures`）、`evidence/mechanism-smoke-failure.json` |

使用约定：每个对外发布的变更在 `acceptance.json` 的 `rollback` 之外注明本清单的适用性（无 Web 组件时 PS/RV 可标 `N/A`）。不做认证或打分。
