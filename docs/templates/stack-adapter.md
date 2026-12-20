# 技术栈适配器（gates.json）

任意栈的仓库都可以在根放一个 `gates.json`，用 `scripts/run_gates.py` 跑出统一收据：

```sh
python3 scripts/run_gates.py --root .            # 跑 gates，写 evidence/gates.json
python3 scripts/run_gates.py --root . --no-write # 只读检查
```

## 格式

```json
{
  "schema_version": 1,
  "stack": "python",
  "gates": [
    {"id": "lint", "command": ["ruff", "check", "scripts", "tests"]},
    {"id": "tests", "command": ["python3", "-m", "unittest", "discover", "-s", "tests"], "required": true},
    {"id": "nightly", "command": ["..."], "required": false}
  ]
}
```

- `id` 唯一；`command` 为非空字符串数组（在项目根执行）；`required` 默认 `true`。
- 没有 `gates.json` → `SKIP`（退出 0，不写收据）；记录不合法 → `FAIL`。
- 全部 required PASS → `PASS`；否则 `FAIL`。可选 gate 失败只记在收据里，不改变总结果。
- 收据 `evidence/gates.json`：`gates[]`（id、required、command、exit_code、duration_ms、status、stderr_tail）、`sources`（gates.json 摘要）、`environment`、`limits`。

## 样例

- `stack-adapters/python.gates.json`
- `stack-adapters/node.gates.json`
- `stack-adapters/android.gates.json`

## 规则

1. 只有跑过 PASS 的栈/宿主才能写进 `docs/platform-coverage.md` 的 ✅；其余 `NOT_RUN`。
2. 平台差异（Windows 下 `./gradlew` → `gradlew.bat`、`python3` → `python`）放在适配器/文档里，不要假装一份命令通用。
3. 适配器只负责“跑与记录”，不负责“优化”。
