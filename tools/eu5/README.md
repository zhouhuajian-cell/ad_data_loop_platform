# 欧洲 5 国统一视觉索引

启动于 2026-12-31。使用已有 visual-country-v1 活动库和 GPU Hub，仅给队列当前国家登记 LYNK01 logs_new 欧洲 2M 前视原始帧。顺序 AT、CZ、BG、DE、ES 取自 feeds/lynk01.json 的前五项。独立于原 TSR 抽样任务，不提交人工复核或分类挖掘。按实际目录遍历，跳过 8M 和链接，已有解码图片优先。分片内按时间戳排序，图片按路径和版本复用，单独保留来源关系，缺向量交给已有编码器。

运行 tools/eu5/status.ps1 查看服务器状态。Registered 是当前批次已登记数，不是国家总帧数。Vectors 为活动向量数减初始向量数加本批复用，其他源同时写入同一分片时需按 origins 复算。Pending 和 Retry 为国家分片数据。等待缺向量数降到 2000 以内再加入下一段，遇到前台 Clip 或分类复核任务暂停追加。末段处理后等待常规积压清空再换国，失败帧由原服务重试，无法解析的 split 文件见 split-errors.log。

服务端 /data/avsynth/state/visual-country-v1/eu5-20261231/queue.json、各国 .segments 和 journalctl -u adloop-eu5-index。systemd 独立单元 adloop-eu5-index 开机自启，挂载 /mnt 只读，写入限本地队列和 db。中断重启从已登记分段续扫，数据库以路径去重。原 adloop-visual-country-v1 保持不变。需停止本次追加时只操作 adloop-eu5-index，已登记帧将继续向量化。
