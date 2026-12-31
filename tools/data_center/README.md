# 数据中心 2026-12-31
基线 b601ef6。生产目录 /opt/ue5_releases/data-center-1231，入口 /v2/warehouse。
保留原有真实分布、帧级标签、仿真组件和任务链接。原数据管理页跳转到 ?tab=assets。
接入 8010 原有 importmap，仅读取服务端快照。独立管理库定时更新后由 adloop-catalog-web.path 触发发布。
目录以 PostgreSQL inventory.frames 的唯一位置为单位。FP16 是附加特征，业务引用按次，Clip 按段，挖掘资产按记录，已完成池按帧次，仿真按产出配对。各口径不可相加。
趋势从首次发布起保留最近 31 个有记录的日期，不补造缺失日期。
发布前在发布目录运行 python3 -B release.py，按输出核对预览及入口摘要，执行 python3 -B verify.py。发布使用 release.py publish 加核定的入口摘要。上线后核验 verify.py live。回退使用 release.py rollback，仅在当前文件仍匹配本次上线版本时生效。
后续前端构建需保留路由、内容哈希映射和快照发布脚本，旧版 tools/asset_catalog/publish.py 已由本目录的 publish.py 替代。前端基线变化时重新核对哈希与组件结构。
