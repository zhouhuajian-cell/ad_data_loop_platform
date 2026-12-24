# `mining/` — AD Data Mining（数据挖掘底座代码归档）

本目录是 `zhouhuajian-cell/ad_data_mining`（提交 `000c049`，`2026-12-08`）的完整代码快照，已统一收口至主仓以便**单仓管理与换机迁移**。

- **对应服务器目录**：`/opt/ad_mining`（运行时底座：**共享 Python `venv`、基础 `.pt` 权重、`index_store`、`workspace/mining.db`**）
- **重要原则**：**不要**在服务器上把 `/opt/ad_mining` 和 `/opt/ue5_synth` 强行合并，因为主平台中有 114 处引用了 `/opt/ad_mining/...` 绝对路径，且 `venv` 与 `Hub 1.0.1` 的模型/构建校验依赖这些路径。
- **新服务器迁移指引**：请直接参照 [docs/DEPLOY_NEW_MACHINE.md](docs/DEPLOY_NEW_MACHINE.md) 与 [requirements.lock.txt](requirements.lock.txt)（含 103 个锁定包、必需模型权重清单与 HuggingFace 缓存说明）。
- **已排除文件**：`TT.jpg` 示例图与原仓库 `.gitignore` / `.git`。
