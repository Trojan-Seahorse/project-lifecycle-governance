# root-bootstrap Specification

## Purpose

提供 portable bundle 的校验与解包：读取 manifest、逐文件核对 sha256，解包到空目录并报告工具版本；损坏或目标非空时失败。

## Requirements

### Requirement: Bundle bootstrap

`bootstrap_root.py --bundle <tar.gz> --dest <dir>` SHALL 读取 `lifecycle-governance/bundle-manifest.json`（须为对象，`files` 为对象数组）、逐文件校验 sha256、拒绝绝对路径、`..`、未规范化路径、重复路径、文件与父目录冲突的清单，以及越出目标目录的符号链接，并把文件解到不存在或为空的目录；内容不符、缺少文件或目标非空 SHALL 返回 `FAIL`；成功后 SHALL 报告已安装的 python3/node/openspec/ruff/just 版本（版本不符记 warnings）。

#### Scenario: Bootstrap extracts a verified bundle
- **WHEN** 对完好的 bundle 运行且目标目录为空
- **THEN** 返回 PASS，文件数与 manifest 一致且文件已解出

#### Scenario: Tampered content is rejected
- **WHEN** bundle 内文件内容与 manifest 的 sha256 不一致
- **THEN** 返回 FAIL

#### Scenario: Destination is not empty
- **WHEN** 目标目录已有文件
- **THEN** 返回 FAIL

#### Scenario: Manifest is malformed
- **WHEN** 清单不是 JSON 对象、`files` 条目不是对象，或路径含 `.`/`a//b`/重复项/与父目录冲突
- **THEN** 返回 `FAIL` 而不抛出未捕获异常
