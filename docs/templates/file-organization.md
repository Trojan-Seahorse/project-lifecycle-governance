# 项目文件组织约定（模板）

> 适用于任何采用本脚手架的根；只写约定与检查清单，不写死宿主路径。
> 机器检查：`python3 scripts/verify_workspace.py --root .`（`make workspace`）。

## 1. 根目录只放“入口 + 配置”，不放草稿

允许的根文件（默认）：`AGENTS.md`、`START.md`、`README.md`、`PORTABLE.md`、`Makefile`、`justfile`、`gates.json`、`scaffold.json`、`ruff.toml`、`.gitignore`、`deployment.json`（运行期清单）；如带 `LICENSE`，在 `scaffold.json` 的 `workspace.root_files` 里登记。

允许的根目录（默认）：`docs/`、`research/`、`openspec/`、`scripts/`、`tests/`、`evidence/`。

- 研究/调研/评估备忘：放 `research/`，文件名 `主题-YYYYMMDD.md`（例：`根因治理-权威方案-20261213.md`）。
- 其它根级文件/目录如需保留，写进 `scaffold.json` 的 `workspace.root_files` / `workspace.root_dirs` 白名单，而不是随手放（例：本仓库把 `LICENSE` 列入 `workspace.root_files`）。

## 2. 固定位置（事实正本）

| 内容 | 位置 |
|---|---|
| 行为规格 | `openspec/specs/<capability>/spec.md` |
| 在办变更 | `openspec/changes/<change-name>/`（`proposal.md`、`design.md`、`specs/`、`tasks.md`、`acceptance.json`） |
| 归档 | `openspec/changes/archive/YYYY-MM-DD-<change-name>/` |
| 命令证据 | `evidence/*.json`（sha256 绑定来源；不手改） |
| 模板 | `docs/templates/` |
| 决策说明 | `docs/` 下的 md |

## 3. 命名

- 变更名：小写 kebab-case（`add-perf-gate`）；归档前缀由 OpenSpec 自动加 `YYYY-MM-DD-`。
- 文档：`<主题>.md`；带日期的研究/决策类加 `-YYYYMMDD`。
- 收据：`evidence/<检查名>.json`（如 `code-gate.json`、`resume-path.json`）；证据文件名不随意改（收据与摘要绑定）。

## 4. 证据保留与清理

- `evidence/` 的收据**不手改**：来源文件变了，摘要不匹配即 FAIL（重新跑检查刷新）。
- 归档变更保留 `acceptance.json`、`signoff.json`、`perf.json`（如有）与 specs 引用；不要因为归档删证据。
- 允许归档/压缩“已归档且不属于当前 deployment 引用”的旧收据（移到 `evidence/archive/` 并记录）；不得删除被 `deployment.json` 引用的收据。
- 证据清理前跑一次 `make status ARGS="--verify"` 确认当前全 PASS 并记录清理清单。

## 5. 不入库（`.gitignore`）

必须忽略运行期状态与缓存：

```
evidence/
deployment.json
.ruff_cache/
__pycache__/
*.pyc
```

## 6. 大文件与二进制

- 不把安装包、镜像、数据库、日志、生成物提交进 git；需要保留就放外部存储或按需下载（见 `docs/templates/tooling-install.md`）。
- git 仓库可启用 `pre-commit` 的 `check-added-large-files`（见 `docs/templates/git-hooks-and-ci.md`）。

## 7. 临时文件

- 临时/草稿放 scratch 目录（如系统临时目录或 `TMPDIR`），任务结束清理；不要落在根目录。
- 生成物（报告、渲染物）放 `docs/` 或明确输出路径；不留在根。

## 8. 检查清单

- [ ] 根目录只有入口/配置 + 允许的目录（`make workspace` PASS）
- [ ] 研究类 md 都在 `research/`，文件名带日期
- [ ] `evidence/` 只由检查脚本写；没有手工改
- [ ] `.gitignore` 忽略 `evidence/`、`deployment.json`、缓存
- [ ] 无大文件/二进制/凭据入库
