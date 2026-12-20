# 性能预算与测量门（perf.json）

## 什么时候用

只有变更**声明了可测的性能预算**才用；没有预算不建、不跑、不优化（研究结论：支持自动测量与回归门，不支持默认的自动优化器）。

## perf.json（放在 change 目录内）

```json
{
  "schema_version": 1,
  "command": ["python3", "scripts/bench_demo.py"],
  "repeats": 5,
  "metric": "wall_ms",
  "threshold": 250,
  "sources": ["scripts/bench_demo.py"]
}
```

- `command`：argv 数组，在项目根执行；退出码非零即 FAIL。
- `repeats`：1–20，取**中位数**与阈值比较（对宿主机噪声更稳）。
- `metric`：`wall_ms`（默认）或 `max_rss_kb`。
- `threshold`：正数，单位随 metric。
- `engine`（可选）：`internal`（默认）或 `hyperfine`。`hyperfine` 时用 `hyperfine 2.0.0` 的 `--runs N --export-json`，读 `results[0].summary.time_wall_clock.median`（秒→毫秒；`max_rss_kb` 用 `memory_peak_resident`），收据记 `engine`/`tool_version`；找不到 hyperfine → `BLOCKED`（退出码 2）。
- `sources`（可选）：纳入收据摘要绑定的相对路径。

## 运行与读回

```sh
make perf CHANGE=<change-name>
# 或 python3 scripts/verify_perf.py --root . --change <name> [--no-write]
```

- 没有 `perf.json` → `SKIP`（退出 0），不写收据。
- 有 `perf.json` → 写 `evidence/perf.json`：`samples`、`median`、`threshold`、`command`、`sources`、`environment`（Python、platform、cpu_count、loadavg）、`limits`。
- `--no-write` 只读检查。
- 收据的 `limits` 固定写明：单机墙钟测量，不可跨机比较；只测量不优化。

## 规则

1. 没有 profiling/测量证据，不做优化（无预算不优化）。
2. 优化前后必须同机同命令、行为等价测试全过；`before/after` 写进 description，不空口。
3. 阈值由变更作者给出（与验收标准同层）；agent 不得凭空造阈值。
4. 不把 perf 放进 `make check`：默认 0 成本。
