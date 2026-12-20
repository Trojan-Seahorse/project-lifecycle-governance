# git 仓库接入样例（pre-commit + GitHub Actions）

脚手架只提供“接入位”；下面两段是已在本机验证过的写法样例（pre-commit 见 <项目A>），
CI 部分未在任何仓库推送验证，按需复制到 git 仓库后再实测。

## pre-commit（只需本地 `.git`，不需要 GitHub）

`.pre-commit-config.yaml`：

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: check-json
      - id: check-yaml
      - id: check-merge-conflict
      - id: check-added-large-files
      - id: end-of-file-fixer
      - id: trailing-whitespace
  - repo: local
    hooks:
      - id: python-ast
        name: python ast parse
        entry: python3 -c "import ast,sys; [ast.parse(open(f, encoding='utf-8').read(), filename=f) for f in sys.argv[1:]]"
        language: system
        types: [python]
```

```sh
pre-commit run --all-files
pre-commit install          # 写入 .git/hooks/pre-commit
```

注意：`end-of-file-fixer` / `trailing-whitespace` 会**改写**文件（首次可能批量修空白）；不需要改文件时删掉这两条。

## GitHub Actions（需要 GitHub 远端；本地 git 用不了 Actions）

`.github/workflows/check.yml`：

```yaml
name: check
on: [push, pull_request]
jobs:
  test:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
        python: ["3.14"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
      - run: python -m unittest discover -s tests
```

仅本地 git 的仓库：用 `pre-commit` hook 或 `just check`/`make check` 代替；`act`（Docker）可本地跑 workflow，未验证。
