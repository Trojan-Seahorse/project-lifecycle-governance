# 工具安装固定剧本（openspec / ruff）

一次性动作；按固定版本 + 校验值执行，不需要每次人工审批。装完用 `--version` 读回。
所有路径均在 `<HERMES_HOME>` 下（不放系统目录）。

## ruff 0.17.8（静态门禁）

```sh
cd <HERMES_HOME>/cache/scratch
curl -fsSL -o ruff.tar.gz \
  https://github.com/astral-sh/ruff/releases/download/0.17.8/ruff-x86_64-unknown-linux-musl.tar.gz
echo "fdd7fac9ac7658db5c045c6683438e08e3f524f9bad68ed7e898b96e3915b96e  ruff.tar.gz" | sha256sum -c -
tar xzf ruff.tar.gz
install -m 0755 ruff-x86_64-unknown-linux-musl/ruff <HERMES_HOME>/bin/ruff
<HERMES_HOME>/bin/ruff --version   # 期望: ruff 0.17.8
```

## openspec 2.4.1（规格 CLI）

```sh
mkdir -p <HERMES_HOME>/tools/project-lifecycle && cd <HERMES_HOME>/tools/project-lifecycle
npm install --omit=dev --no-audit --no-fund @fission-ai/openspec@2.4.1
# 核对 npm 记录的 integrity（与 deployment.json components.openspec.npm_integrity 一致）：
node -e "const p=require('./package-lock.json');const k=Object.keys(p.packages).find(x=>x.endsWith('@fission-ai/openspec'));console.log(p.packages[k].version, p.packages[k].integrity)"
# 期望 version 2.4.1、integrity sha512-sHQEVw9/o4K4CVLONr8kt2zIAUqruOw8snOz7AS4SdaXuecGLLJgkyO0/GXC5pD6ad2SLltXkm57+Cs4gGlI+A==
```

包装脚本 `<HERMES_HOME>/bin/openspec`（关闭遥测）：

```sh
#!/bin/sh
export OPENSPEC_TELEMETRY=0
export DO_NOT_TRACK=1
exec node <HERMES_HOME>/tools/project-lifecycle/node_modules/@fission-ai/openspec/bin/openspec.js "$@"
```

装完读回：`openspec --version` → `2.4.1`。

## 验收

- `<HERMES_HOME>/bin/ruff --version` 输出 `ruff 0.17.8`
- `openspec --version` 输出 `2.4.1`
- `docs/templates/adr-and-design-questions.md`、`ears-scenarios.md` 按本剧本引用的版本不变

## just 1.60.0（跨平台任务入口）

```sh
cd <HERMES_HOME>/cache/scratch
curl -fsSL -O https://github.com/casey/just/releases/download/1.60.0/just-1.60.0-x86_64-unknown-linux-musl.tar.gz
echo "c8f0c3c43a4ad4061857a491d23427f2828f24cff2ebb6dd8d8024ba79a131  just-1.60.0-x86_64-unknown-linux-musl.tar.gz" | sha256sum -c -
tar xzf just-1.60.0-x86_64-unknown-linux-musl.tar.gz
install -m 0755 just <HERMES_HOME>/bin/just
just --version   # 期望: just 1.60.0
```

## hyperfine 2.0.0（基准测量）

```sh
cd <HERMES_HOME>/cache/scratch
curl -fsSL -O https://github.com/sharkdp/hyperfine/releases/download/v2.0.0/hyperfine-v2.0.0-x86_64-unknown-linux-musl.tar.gz
echo "38e59087bd65520930a13cf513d8a493b7043741e8ad62349a8a9929eb61bc5c  hyperfine-v2.0.0-x86_64-unknown-linux-musl.tar.gz" | sha256sum -c -
tar xzf hyperfine-v2.0.0-x86_64-unknown-linux-musl.tar.gz
install -m 0755 hyperfine-v2.0.0-x86_64-unknown-linux-musl/hyperfine <HERMES_HOME>/bin/hyperfine
hyperfine --version   # 期望: hyperfine 2.0.0
```

## uv 0.14.0（Python 版本/依赖）

```sh
cd <HERMES_HOME>/cache/scratch
curl -fsSL -O https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-unknown-linux-musl.tar.gz
curl -fsSL -O https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-unknown-linux-musl.tar.gz.sha256
sha256sum -c uv-x86_64-unknown-linux-musl.tar.gz.sha256   # 期望 faea6f7a…
tar xzf uv-x86_64-unknown-linux-musl.tar.gz
install -m 0755 uv-x86_64-unknown-linux-musl/uv <HERMES_HOME>/bin/uv
uv --version   # 期望: uv 0.14.0
```

## pre-commit 4.7.0（本地 git hook）

```sh
uv tool install pre-commit
ln -sf <HERMES_HOME>/home/.local/bin/pre-commit <HERMES_HOME>/bin/pre-commit
pre-commit --version   # 4.7.0
```
（uv tool 的 bin 在 `<HERMES_HOME>/home/.local/bin`，不在 PATH，需链到 `<HERMES_HOME>/bin`。）

## trivy 0.77.0（secrets/依赖扫描）

```sh
cd <HERMES_HOME>/cache/scratch
curl -fsSL -O https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.tar.gz
echo "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6  trivy_0.77.0_Linux-64bit.tar.gz" | sha256sum -c -
tar xzf trivy_0.77.0_Linux-64bit.tar.gz trivy && install -m 0755 trivy <HERMES_HOME>/bin/trivy
trivy --version   # 0.77.0
```

## semgrep 1.190.0（多语言静态安全）

```sh
uv tool install semgrep
ln -sf <HERMES_HOME>/home/.local/bin/semgrep <HERMES_HOME>/bin/semgrep
PYTHONPATH= semgrep --version   # 1.190.0（必须清空 PYTHONPATH，否则 Hermes venv 的 py3.14 site-packages 污染其 py3.12）
```
