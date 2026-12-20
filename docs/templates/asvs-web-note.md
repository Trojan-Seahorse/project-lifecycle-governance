# OWASP ASVS 5.0.0 使用说明（Web 变更时）

- 仅当变更涉及 Web 入口、认证、会话、输入校验时取用；非 Web 变更不适用。
- 方法：从 ASVS 5.0 中取相关章节的条目编号（如 V1 编码与净化、V2 认证、V3 会话、V5 输入校验），
  在 `acceptance.json` 的 clauses 里以 `requirement: "ASVS Vx"`、`scenario: <条目>` 引用，并给出验证方式。
- 不整体认证，不把“通过 ASVS 清单”写成安全证明；结论只写已验证的条目与未验证项。
- 标准位置：OWASP Application Security Verification Standard 5.0.0（2025）。
