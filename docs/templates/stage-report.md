# 阶段性报告 · <项目名>（截至 <YYYY-MM-DD>）

- 项目：<项目名 / 根路径>
- 当前阶段：<复制 `START.md` 的「项目全生命周期阶段：」行内容>
- 报告周期：<起> ~ <止>
- 阅读对象：项目负责人 / 利益相关人

> 填写规则（交付前删除本块）
> 1. 只填实测值；未测写 `NOT_RUN`；数字以命令输出为准。
> 2. 不宣称未测量的效果 / 成本 / 收益。
> 3. 变更名与归档名照抄，不要改写。

## 1. 一句话进展

<本期做到了什么程度；下一步是什么。>

## 2. 本期完成的工作（按时间）

| 日期 | 变更 / 事项 | 内容 | 结果 |
|---|---|---|---|
| <MM-DD> | <变更名或简短标题> | <做了什么> | <PASS / 已归档 / …> |

## 3. 当前状态（实际读数）

| 项目 | 值 |
|---|---|
| 在办变更 | <`lifecycle_status --json` 的 `selection`> |
| 交付状态 | <`delivery_status`> |
| 业务采用 / 真实效果 / 成本 | <`business_adoption` / `real_task_effectiveness` / `cost_saving`> |
| 验证结果（`--verify --smoke`） | <逐项 PASS/FAIL/…> |
| 最近绑定证据 | <x/x PASS> |
| 主规格 / 归档 | <N> / <N> |
| 单元测试 | <N> 项 |
| 脚本 / 测试 / 文档 | <N> / <N> / <N> |
| 工具版本 | <...> |
| 可移植包 | 见 `python3 scripts/export_portable_bundle.py` 输出（不手抄摘要） |

## 4. 阶段对比（可选）

| 指标 | 上期 | 本期 |
|---|---|---|
| 单元测试 | <...> | <...> |
| 主规格 / 归档 | <...> | <...> |
| <其他指标> | <...> | <...> |

## 5. 下一步（建议顺序）

1. <...>
2. <...>

## 6. 风险与提醒

| 风险 | 现状 / 处置 |
|---|---|
| <...> | <...> |

## 7. 复核命令

```sh
make status ARGS="--verify --smoke"
make check
openspec validate --all --strict --no-interactive
openspec validate --archived --strict --no-interactive
```
