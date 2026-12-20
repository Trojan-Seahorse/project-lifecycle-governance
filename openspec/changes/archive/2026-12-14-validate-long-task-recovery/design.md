# Design

## Context

参见 proposal.md。本次固定 v3.32.1；已核对的主分支提交相对固定提交只增加文档。直接API与网页提取的latest响应出现不同tag，不以latest选择安装版本。安装快照文件保持上游原字节，采用本地布局只是为完整携带 Hermes 技能资产，扫描结果仍保留。

## Goals / Non-Goals

验证日常恢复路径、安装许可和状态维护成本。测试通过不代表通用安全保证或token节省；本轮不修改框架、扫描器或个人配置来掩盖失败。

## Decisions

- 固定上游提交和内容摘要；测试代码单独放入 qa-env，避免改变 Hermes 运行依赖。
- 所有运行探针使用独立 HERMES_HOME 和新进程，通过真实 Hermes cwd/profile API，不接入用户会话存储。
- CAUTION 为确认型准入，DANGEROUS 为硬阻断；是否值得装还需看资产完整和日常语义，不能仅把非零退出视为恶意证明。
- OpenSpec 的 tasks.md 继续为本次工作唯一任务表。PWF 探针只用合成计划；不在真实工作区复制一份同内容任务表。
- 原版 Hermes bundle 的命令与文档逐条对应；特别检查 --validate 和编辑后attestation恢复。

## Risks / Trade-offs

- [Windows专用路径未覆盖] → 在报告列出3个junction跳过，不外推到Windows。
- [插件进程内运行、调用私有Hermes API] → 安装后即有宿主权限和升级兼容成本；仅凭测试不降低该边界。
- [两个规划系统重复写入] → 限域评估，不作为全局默认；若流程不能避免重复，保留单一任务正本。
- [重签注会刷新运行计数] → 实测并列为成本，避免“重新初始化不覆盖文件”被误解成无副作用。

## Migration Plan

以 review/evidence 交付采用结论；安装/启用与扫描确认是独立步骤，不能换名打包绕过未获准的决定。退出时保留普通文件与证据，测试环境可闲置，不新增后台服务。
