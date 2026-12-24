# 维护副本（Docker 探针）

`scripts/probe_bounded_handoff.py` 的守卫要求 `--root` 在 `<HERMES_HOME>` 之下（否则报
`Run the reviewed candidate before copying it to a protected workspace`）。工作区 `<workspace>/...`
不满足，所以探针在**维护副本**里跑：

- 路径：`<HERMES_HOME>/tools/project-lifecycle/hardening-candidate`
- 现状（2026-12-20）：9 个 scripts（2026-12-19 版本），`evidence/` 里是旧的 bounded 收据

## 同步规则（改探针时）

1. 从目标根复制 3 个脚本到副本 `scripts/`（逐字节一致）：
   `probe_bounded_handoff.py`、`bounded_fixture.py`、`evidence_state.py`；
   并同步副本根的 `AGENTS.md`（收据绑定它，不同步会 `FAIL: Source changed`）
2. 在副本根执行（`cd` 到副本）：
   ```sh
   python3 scripts/probe_bounded_handoff.py boundary --root .
   python3 scripts/probe_bounded_handoff.py agent --root .
   ```
3. 收据按源码 sha256 绑定；把 `evidence/bounded-boundary.json`、`evidence/bounded-agent.json`
   拷回目标根 `evidence/`。
4. 目标根 `python3 scripts/lifecycle_status.py --root . --json` 确认 `last_bound_evidence` 的
   `bounded_tools` / `bounded_agent_handoff` 为 PASS。

## 注意

- 探针固定镜像、断网、无凭据；改变脚本即令旧收据失效（FAIL），需重跑。
- 副本与主区之间**没有自动同步**，按上面四步手工做。
