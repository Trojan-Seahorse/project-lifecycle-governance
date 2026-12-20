# Design

## Context

质量核验（2026-12-20）发现 O-01 原描述用 hyperfine 1.x 的 JSON 字段（2.0.0 已改）、O-04 缺身份源参数、O-06 未定义默认行为、O-10 未文档化。本变更按核验后的设计实现。

## Decisions

1. **hyperfine 引擎**：`perf.json` 加 `engine`（`internal` 默认 / `hyperfine`）。hyperfine 调用 `--runs N --export-json <tmp> --style none <cmd>`；命令用 `shlex.quote` 拼字符串（POSIX；限制写入 `limits`）；解析 `results[0].summary.time_wall_clock.median`（秒→毫秒，或 `memory_peak_resident` → kb）；`measurements` 作 samples；收据加 `engine` 与 `tool_version`。binary 缺失 → `BLOCKED`（退出 2）；`engine` 非法 → FAIL。
2. **签核验签**：`signoff.json` 同目录存在 `signoff.json.sig` 时，`verify_signoff.py --signers <allowed_signers> --identity <name>` 调 `sign_receipt.py verify`（namespace `lifecycle-evidence`）；未给参数或验签失败 → FAIL；无 `.sig` 时行为不变。
3. **bootstrap**：`bootstrap_root.py --bundle <tar.gz> --dest <dir>`：读 `lifecycle-governance/bundle-manifest.json`，逐文件校验 sha256、拒绝 `..`/绝对路径、目标目录必须不存在或为空；解包后报告 python3/node/openspec/ruff/just 版本，openspec≠2.4.1 或 ruff≠0.17.8 记 warnings；缺失只报告不失败。
4. **O-10**：`docs/maintenance-copy.md` 写清用途与四步同步；不做自动同步。
5. 未做：O-03/O-05/O-13（需 CI 或先定 evidence 列 schema），留 backlog。

## Risks

- hyperfine 用 shell 引号（POSIX）；Windows 未验证 → 写进 limits。
- 验签依赖用户提供 signers 文件；不提供时若存在 .sig 会 FAIL（fail-closed，有意）。
