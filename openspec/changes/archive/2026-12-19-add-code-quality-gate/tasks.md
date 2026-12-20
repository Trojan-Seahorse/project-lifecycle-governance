# Tasks

## 1. Contract

- [x] 1.1 把 85 项单元测试纳入 make check，并新增 make test（含父 make 环境下 stdout 可解析性修复）
- [x] 1.2 固定 ruff 0.17.8 与检查范围（scripts/、tests/），取得安装许可
- [x] 1.3 定义 evidence/code-gate.json 的字段与五态语义

## 2. Implementation

- [x] 2.1 新增 scripts/verify_code_gate.py：调用 ruff check 与 ruff format --check，写收据并绑定 sources 摘要与 ruff 版本
- [x] 2.2 Makefile 新增 lint 目标并接入 check
- [x] 2.3 lifecycle_status / evidence_state / capture_deployment 增加 code_gate 核验
- [x] 2.4 测试：假 ruff 夹具覆盖 PASS、违规、缺工具、来源变化

## 3. Delivery

- [x] 3.1 更新 START.md、PORTABLE.md、docs/standards-adoption.md
- [x] 3.2 make check、严格规格校验、归档
