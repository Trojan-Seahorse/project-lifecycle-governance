# Design

## Context

EffiBench/EffiBench-X 显示 LLM 生成代码效率普遍低于人类；PatternBench 指出仅看 speedup 会误判（需优化忠实性）；vibe coding 实证显示测试覆盖不到 53%。研究支持度量与回归门，不支持默认的自动优化器（Knuth：过早优化；可验证变换集之外 LLM 不可靠）。

## Decisions

1. **opt-in**：只有 change 目录存在 `perf.json` 才测量；缺省 `SKIP`，不写收据。不进 `make check`（默认 0 成本）。
2. **schema**：`schema_version:1`、`command`（argv 字符串数组）、`repeats`（1–20，默认 1）、`metric`（`wall_ms`/`max_rss_kb`，默认 `wall_ms`）、`threshold`（正数）、可选 `sources`（相对路径列表，纳入摘要绑定）。
3. **判定**：重复运行取中位数，`median <= threshold` 为 PASS，否则 FAIL；命令非零退出记 FAIL 并写 `problems`。收据 `evidence/perf.json` 记录 samples / median / environment（Python 版本、platform、machine、cpu_count、loadavg）/ sources / limits。
4. **不优化**：脚本只测量；不做自动重写、不做跨机比较（limits 明示）。
5. **`--no-write`**：供 `--verify` 式只读调用，不创建/更新收据。

## Risks / Trade-offs

- 宿主机负载波动 → 单机测量，多 repeats 取中位；`limits` 明示不可跨机比较；阈值由变更作者给出。
- 性能预算可能被遗忘 → 只有声明才测；属于功能层输入，与验收标准同层，agent 不能凭空填。

## Migration Plan

新增脚本 + 测试 + 模板 + Makefile 目标；本 change 不声明 perf.json（证明 SKIP）；`make check`、严格校验、归档。
