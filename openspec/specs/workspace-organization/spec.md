# workspace-organization Specification

## Purpose

约定项目根的文件与目录布局，并提供一个只读检查器，让“根目录是否整洁、证据与忽略项是否在位”可以被机检。

## Requirements

### Requirement: Root layout check

`verify_workspace.py --root <根>` SHALL 检查根目录：普通文件须在白名单内（默认 AGENTS.md、START.md、README.md、PORTABLE.md、Makefile、justfile、gates.json、scaffold.json、ruff.toml、.gitignore、deployment.json），目录须在白名单内（默认 docs、research、openspec、scripts、tests、evidence），点开头文件跳过；`scaffold.json` 的 `workspace.root_files`/`workspace.root_dirs` 可扩展白名单。出现未列入的根条目 SHALL 返回 FAIL 并列出；否则 PASS。

#### Scenario: Clean root passes
- **WHEN** 根目录只有白名单内文件/目录
- **THEN** `verify_workspace.py` 返回 PASS

#### Scenario: Unexpected root file fails
- **WHEN** 根目录出现白名单外的文件（如 `scratch-notes.md`）
- **THEN** 返回 FAIL 并列出该文件

#### Scenario: scaffold workspace allowlist extends defaults
- **WHEN** `scaffold.json` 的 `workspace.root_files` 列出了某根文件
- **THEN** 该文件不再被报为意外条目，检查返回 PASS

### Requirement: Ignore list presence

`.gitignore` 存在时，`verify_workspace.py` SHALL 要求其包含 `evidence/`、`deployment.json`、`.ruff_cache/`、`__pycache__/` 这些忽略项；缺失 SHALL 返回 FAIL。没有 `.gitignore` 时不报错。检查器 SHALL 对仓库自身根返回 PASS。

#### Scenario: Missing ignore entry fails
- **WHEN** `.gitignore` 缺少 `evidence/` 等必需忽略项
- **THEN** 返回 FAIL 并指出缺项

#### Scenario: Repository root layout passes
- **WHEN** 对仓库自身根运行检查
- **THEN** 返回 PASS
