# Design

- 默认白名单：根文件 `AGENTS.md`、`START.md`、`README.md`、`PORTABLE.md`、`Makefile`、`justfile`、`gates.json`、`scaffold.json`、`ruff.toml`、`.gitignore`、`deployment.json`；根目录 `docs/`、`research/`、`openspec/`、`scripts/`、`tests/`、`evidence/`。点开头文件跳过。
- `scaffold.json` 可用 `workspace.root_files` / `workspace.root_dirs` 扩展白名单（不写死各项目自定义目录）。
- `.gitignore` 存在时要求含 `evidence/`、`deployment.json`、`.ruff_cache/`、`__pycache__/`；不存在不报（单机可无 git）。
- 只检查布局事实，不检查内容质量；不自动移动文件（移动由人/变更执行）。
- 迁移：8 份 `*-20261213.md` 从根移到 `research/`，内部主机名/账号/路径已脱敏。
