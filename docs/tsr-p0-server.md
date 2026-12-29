# TSR P0 本机看板

集成页面后执行以下命令，浏览器使用启动时打印的 127.0.0.1 地址。

    python -B tools/tsr_p0_server.py --root JOB_DIR --page dashboard/static/tsr-p0/index.html --port 8080

每个实例对应一个可信本地目录。启动时读取可信 UTF-8 页面，仅允许其中普通 script 标签内的脚本哈希。报告只作为独立 JSON 返回，页面用 textContent 展示。仅开放 / 和 /api/summary 读取，不托管样本路径。样图可使用页面支持的内嵌位图 data URL。

每次刷新读取 summary.json，缺失时读取同结构 progress.json。至少提供字符串 job_id 和 counts.scanned 非负整数。写入方应原子替换文件。写入中解析失败或任务不匹配返回 503，页面保留旧值等待刷新。

只读复盘只需 summary.json。允许控制需另有 job.json（例如 {"job_id":"a","controls":true}）及 queue.db 中对应已入队任务。POST /api/stop 和 /api/resume 要求同源 Host 和 Origin、application/json 和仅含 job_id 的对象。停止后 summary.state 显示 stopped，已领取工作可继续。恢复仅开放领取，旧进度若仍为 stopped 或 paused 则显示 queued。服务不拉起工作进程。Host 和 Origin 检查针对浏览器，不能防止本机其他程序伪造请求。

    python -B -m unittest discover -s tests -p test_tsr_p0_server.py -v
