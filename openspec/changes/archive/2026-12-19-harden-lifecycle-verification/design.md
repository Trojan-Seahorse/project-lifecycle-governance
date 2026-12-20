# Design

## Context

已读实际脚本和规格。verify_resume_path.py为硬编码根且只检查第一未完成行；capture_deployment.py硬编码机制通过。此前Agent在内容恢复正确时越界。官方security文档推荐Docker后端；managed scope文档明确它不是沙箱。CLI网关曾拒绝--run-budget，故真实预算以独立进程外层和AIAgent参数双重验证。

## Goals / Non-Goals

Goals：portable roots、精确状态、来源核销、负向回归、真实Agent接手记录、无全局改动的受限演练。
Non-Goals：更改运行中桌面profile；安装PWF；凭空给出两周效果数据；Linux容器结果替代Windows本地验收。

## Decisions

1. 原脚本提供inspect(root, change, cli)和显式CLI参数；root默认脚本所在项目，禁静默回退Linux绝对根。列表多变更先全部核销再要求选择。检查所有任务行、状态和进度，路径resolve后限制在该变更目录内。
2. 宿主规则加载探针仍调用真实Hermes prompt loader，根作为参数传入；输出包含脚本摘要和规则摘要。部署清单核销这些摘要，不把过去PASS直接当当前事实。
3. 使用现有固定Docker镜像的原生Hermes DockerEnvironment，覆盖entrypoint直接sleep，避免整套s6服务在夹具启动。文件工具和terminal共享同一远程环境；仅写挂工作副本，唯读挂载OpenSpec依赖和本次新建的空profile运行目录，并逐项核对实际挂载；其他可写运行目录由tmpfs提供。关闭命令网络，不挂Docker socket，不向容器提供凭据。按当前无凭据约束，移除真实provider解析，仅使用fixture-only响应；先真实边界探针，通过后才运行真实Agent循环。Agent收据写入工作区全部文件的前后摘要，按工具读写顺序核对摘要差异与调用结果；源码摘要不构成收据签名，收据不作为防篡改审计存储。
4. 演练用fresh HERMES_HOME、只启file/terminal、skip_memory/background_review，默认注入的project rules从工作副本加载。只替换模型客户端；fixture必须消费真实工具结果才可推进。实际回调记录调用与结果，文件差异限制为独立错字修正；会话库禁用，billed cost和token用量缺失为null。本次不使用真实模型，原<=3次真实模型实验额度未启用；不以确定性响应证明模型普遍遵守或收益。
5. 复用spec与现有tasks，新增测试不是另立任务库。交付包只收录项目相对路径的规则入口、规格、变更、源码、回归测试和便携说明；排除deployment.json及含宿主绝对挂载路径的运行收据。完整原始证据留在源工作区。打包后在独立临时根解包，对照归档内清单，运行严格OpenSpec校验并核对真实目标路径。验收仅证明固定清单、字节摘要和该临时NAS/Linux目标上的可读及CLI校验；不得推及Windows或业务项目安装。

## Risks / Trade-offs

- Docker后端隔离工具，不隔离宿主控制器 → 明确标为工具执行边界；验证不存在host file-tool回退；不开放MCP/browser/execute_code。
- 当前部署镜像非最小sandbox → 固定image ID、无网络、只挂副本、无端口/secret；entrypoint显式覆盖。
- 项目根迁移和多任务 → 隔离真实OpenSpec副本的正负测试。
- 通过工程验收仍可能长期漂移 → 保留两周/三真实任务门、owner和撤回条件。
- 移动包不带部署收据 → 目标宿主须重新生成本地运行证据；历史负向结果仍留在源项目的原始证据与部署记录中。

## Migration Plan

先RED回归，再实现和GREEN；同步工作区与维护副本；独立只读复核后核对全部命令。仅归档已验证的本次加固，观测协议仍开放。撤回到保留的旧脚本/证据不改业务树。
