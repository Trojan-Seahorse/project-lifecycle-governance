# Proposal

## Why

方案此前没有“项目文件管理/整理”模块：只有零散的事实位置约定，根目录可随手堆研究文档（已有 8 份），`evidence/` 无保留/清理规则，`.gitignore` 与根目录白名单没有机检。补上这一块，让工作区布局成为可检查的规格。

## What Changes

- 新增 `docs/templates/file-organization.md`：根目录约定、固定位置、命名、证据保留/清理、忽略清单、大文件、临时文件、检查清单。
- 新增 `scripts/verify_workspace.py`：检查根目录只含允许的入口/配置/目录（可用 `scaffold.json.workspace` 扩展白名单）、`.gitignore` 含必要忽略项。
- `Makefile` / `justfile` 增加 `workspace` 目标；`export_portable_bundle.py` 的必含清单加 `README.md`。
- 根目录 8 份研究备忘移到 `research/` 并脱敏。
- 新规格 `workspace-organization`，4 个测试。

## Capabilities

### New Capabilities

- `workspace-organization`: 工作区布局检查与文件组织约定。

## Impact

脚本、测试、Makefile/justfile、docs/templates、根目录文件移动。
