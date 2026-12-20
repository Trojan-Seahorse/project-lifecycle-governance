# Proposal

## Why

质量核验后保留的脚手架可选增强（O-01/O-04/O-06/O-10）现在落地：hyperfine 可选引擎、签核签名校验、bundle 一键 bootstrap、维护副本流程文档。O-03/O-05/O-13 仍需 CI/设计，留在 backlog。

## What Changes

- `verify_perf.py` 支持 `engine: internal | hyperfine`（默认 internal）；hyperfine 引擎用它自己的 JSON（`results[0].summary.time_wall_clock.median`）并记录 `engine`/`tool_version`；缺 hyperfine → `BLOCKED`（退出 2）。
- `verify_signoff.py` 增加 `--signers/--identity`：存在 `signoff.json.sig` 时调用 `sign_receipt.py verify` 验签；未给参数或验签失败 → FAIL。
- 新增 `scripts/bootstrap_root.py`：校验 portable bundle 的 manifest/sha256 并解包到空目录，报告已装工具版本。
- 新增 `docs/maintenance-copy.md`：Docker 探针维护副本的用途与同步四步。
- 新增/调整测试（PerfGateChecks、CloseoutChecks、BootstrapChecks）。

## Capabilities

### New Capabilities

- `root-bootstrap`: portable bundle 校验与解包。

### Modified Capabilities

- `perf-gate`: 新增 Optional hyperfine engine 要求。
- `change-closeout`: 新增 Signoff signature verification 要求。

## Impact

脚本、测试、文档；不改 Makefile/check 流程；hyperfine/ssh-keygen 缺失时按 BLOCKED/FAIL 处理。
