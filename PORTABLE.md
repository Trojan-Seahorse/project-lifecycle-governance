# 可移植源码包使用说明

## 范围

这是项目工程治理试点的源码与规格包，不是安装器，也不携带已部署状态。解包后的唯一入口为本文；`START.md` 保留源项目的接手记录，里面提到的运行收据不在包内，不能据此把新宿主记为 PASS。

包内包含规则入口、OpenSpec 配置/规格/变更、Python 脚本和回归测试。`bundle-manifest.json` 列出每个文件的相对路径、字节数和 SHA-256；摘要核对只能证明文件一致，不能代替运行测试或来源信任。

排除原宿主的 `deployment.json`、原始 `evidence/`、工具安装目录、凭据、数据库、缓存与临时运行目录。源项目完整收据继续保留，不因打包删除或改写。

## 已测与未测

源项目中，fixture-only 模拟模型接入真实 Hermes AIAgent 循环，真实工具在断网 Docker 合成副本内完成接手和独立错字修改；收据验证 11 次工具调用的成功结果及名称、参数、顺序，所有计划读取均有非空返回，任务文本绑定批准的 fixture 任务，并验证 12 次模型请求都来自 fixture-only。工作区全文件前后摘要用于重算改动路径并与有序工具读写结果交叉核对。当前回归结果以本工作根实际重跑为准；`make check`、`make smoke`、活动与归档严格校验须在本工作根重新执行。Docker 边界与 Agent 探针收据只对本工作根有效，换根后须重跑（见 bootstrap-checklist §4）。收据是普通 JSON；源码摘要和工作区摘要不提供密码学签名或防篡改保障。它只验证确定性调用链与工具隔离，不证明真实模型指令遵守率、质量提升、token 或计费收益。历史真实模型接手的 FAIL_SCOPE 仍然有效，不被模拟演练的 PASS 抵消。

可移植性只验证同一受支持 NAS/Linux 环境换工作根后读回文件和严格规格校验；没有验证 Windows 本地安装。Docker 探针仍是原宿主专用的可选脚本，内含固定镜像与保护边界，不得在 Windows 照搬其 Linux 路径，也不得通过扩大安全根使其运行。

## 使用步骤

1. 解包到新的独立工作根，不覆盖业务项目或现有个人配置。先核对清单，再读取规则和规格。
2. 准备独立安装且版本核对为 2.4.1 的 `openspec`；本包不自动下载、安装或配置工具。Python 核心脚本使用标准库；宿主接入测试另外依赖现有 Hermes 运行环境。
3. 在解包后的 `lifecycle-governance` 目录执行 `openspec doctor --json`、`openspec validate --all --strict --no-interactive` 与 `openspec validate --archived --strict --no-interactive`。
   静态门禁需要固定版本 `ruff 0.17.8`（`make lint`；`make check` 也会运行该门禁步骤）；缺失或版本不符时门禁返回 `NOT_RUN`/`BLOCKED`，不会写 PASS。
4. 运行 `python3 scripts/verify_resume_path.py --root .`，从原始任务读取接手状态；没有在办变更时应为 IDLE，不能当作非空任务恢复成功。
5. 只有在所需宿主依赖齐全时运行完整回归、`make check` 与 `make smoke`。它们会在本工作根创建证据；不得将源项目的运行结果复制为本机 PASS。Docker 探针在 `<HERMES_HOME>` 下的维护副本以固定命令运行（脚本内含固定镜像、断网、无凭据护栏与 root 位置守卫），不需逐次人工审批；收据按源码 sha256 绑定。

## 撤回

本包不创建常驻服务，也不改全局配置。停用新工作根的规则入口并保留规格/证据即可。真实任务试点、Windows 接入和收益评估仍须单独授权与验收。
