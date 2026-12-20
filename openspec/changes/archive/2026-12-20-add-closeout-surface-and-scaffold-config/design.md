# Design

- closeout 汇总通过动态加载同目录 `verify_acceptance.py` / `verify_signoff.py` / `change_lookup.py` 计算，不执行 perf 测量（仅报告是否声明 `perf.json`）。
- `--verify` 的 NOT_RUN 映射以「退出码 2 + stdout JSON result NOT_RUN」为条件，避免把其他退出码 2 误判为 NOT_RUN。
- `scaffold.json` 可选；缺省值保持与历史行为一致；报告 sources 追加 scaffold.json 摘要（存在时）。
- `export_portable_bundle.py` 的 required 列表加入 `scaffold.json`。
- 未改任何外部接口；不新增依赖。
