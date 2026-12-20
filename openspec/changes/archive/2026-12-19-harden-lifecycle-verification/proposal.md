# Proposal

## Why

现有接手检查在无变更时仍笼统报告PASS，脚本绑定NAS绝对路径，部署清单也含硬编码验证结果；规则加载通过不能证明Agent遵守范围。继续试点前必须使这些缺口可被负向测试发现。

## What Changes

- 接手核验支持项目根和指定变更，明确空闲、多任务待选择、可继续、已完成；拒绝越界、损坏和进度不一致。
- 部署清单从可读回且来源匹配的证据生成，不把缺失证据写为PASS，保留历史失败。
- 在独立Docker命令环境中跑真实Agent接手；只挂隔离副本、不给工具凭据或宿主socket，先实测边界再运行。
- 补齐全周期操作说明、成本空值和复评条件、可移植交付包；不推广到业务项目或Windows本地后端。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `change-evidence`: 增加接手选择状态、证据与当前文件核销、受限演练的范围及效果声明条件。

## Impact

仅本试点脚本、测试、证据、OpenSpec记录、操作说明及工具维护目录。复用OpenSpec、AGENTS.md、Hermes Docker后端，无新常驻插件、无全局配置变化。正式效果试点仍遵循至少两周及三个真实任务，不以合成演练替代。
