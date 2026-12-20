# Verification: validate-long-task-recovery

## Completeness

本次7项任务为外部候选复核及采用决定，不包括承诺安装插件。固定来源、三处扫描复核、三组测试、隔离恢复和准入探针、独立复核核销均已完成。采用说明和入口记录已写入，最终 make check/Word 读回完成后归档。

## Correctness

skip_specs=true，新增/修改业务需求映射与场景覆盖不适用。实际机制证据：pwf-hermes-tests.xml（118 passed/3 skipped/8 subtests）；pwf-isolated-runtime.json（跨进程恢复、同日reinit副作用、参数失配、会话选择）；pwf-admission-probes.json（无害项目helper回退对照、真实宿主的三帧合成回放）。

模型行为、Windows junction和真实任务计费未验证，不能报告质量或token收益。latest源响应不一致，因此决定绑定固定提交，不以latest结果选择安装物。

## Coherence

原版源码未改写；隔离qa-env不进入Hermes运行环境；插件未安装/启用；不改AGENTS.md、扫描器或安全配置；现有OpenSpec任务为唯一实施正本。resume-path检查只读取真实任务并落证据，没有新增计划库。

## Decision

暂缓默认采用PWF，采用当前AGENTS/START/OpenSpec原记录接手；这是维护成本和采用门判断，不等同于断言上游不安全或不适合所有用户。

无未解决的本次复核交付阻塞。仍保留候选资产/参数缺口、历史FAIL_SCOPE、真实效果未知等明确限制。归档只代表本次复核与决策完成。
