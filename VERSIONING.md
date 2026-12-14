# 平台版本管理

TSR 从 1.7.2 起，批量流程 batch_walk 在启动时读取 release_versions.json，向 summary.json 和每帧标注写入 tsr_build。version 是运行版本，core_sha256 是五个核心脚本的组合摘要，files 保存各文件 SHA-256。该摘要不覆盖模型、素材、依赖或运行参数。复现时还需保存任务配置、输入、素材和模型版本。

任务中心 versions 是创建任务时的快照。排队期间若发生升级，以输出中的 tsr_build 为实际运行依据。历史 1.7.1 曾包含多个修复，不能由版本号反推代码。回滚时一起恢复发布清单和变更脚本，再核验 /api/platform/versions 和新任务的 tsr_build。

2026-11-24 首次建立版本基线：平台、TSR、OBJ、GND 均为 1.0.0。历史任务未记录版本，不能倒推。

使用语义版本 `主.次.修订`：不兼容或重大流程更新递增主版本；新增兼容能力递增次版本；修复递增修订号。平台通用界面/接口修改更新 platform；模块修改同时更新对应模块。多模块修改逐项更新。每次发布记录日期、版本和变更说明；任务创建时保存平台与模块版本快照。

发布脚本：`python3 /opt/ue5_synth/tools/version_release.py --component obj --part patch --note "说明"`。需先验证对应更改，再递增版本并重载服务；不要用版本号代替质量验证。
