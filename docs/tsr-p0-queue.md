# TSR P0 本地帧队列

每个进程或线程独立创建 tools.tsr_p0_queue.Queue(db_path)，退出调用 close()。数据库放在已有的本机任务目录，允许 SQLite 创建 WAL 和 SHM 文件。使用 WAL NORMAL，进程退出后可恢复，断电可能丢失最近提交。多个进程共用本机时钟。不要跨机器共享数据库。

- enqueue(job_id, frames, batch_size=100) 返回新增数。上游校验帧结构与摘要。首次调用固定批大小，按首次入队顺序从第 1 批开始编号。相同任务相同 frame_id 内容冲突时整次回滚。先入队再停止。
- claim(job_id, owner, lease_seconds=900) 返回 frame、token、batch_id 组成的字典。暂停、无任务或暂时无可领帧时返回 None。过期帧优先。stop(job_id) 仅禁止新领取，resume(job_id) 恢复。
- renew(job_id, token, lease_seconds=900)、finish(job_id, token, result)、fail(job_id, token, reason, max_tries=3) 返回是否接受。False 时丢弃旧操作。按令牌隔离外部临时产物，队列不保证外部副作用只执行一次。
- stats(job_id) 返回 pending、running、done、failed 四项计数，过期计入 pending。finish 一律计入 done，由上游提供完整 JSON 字典（建议含 frame_id、status、attempts）。仅显式 fail 累计重试次数，达到上限计入 failed，生成含 frame_id、status=failed、reason 和历次失败 attempts 的字典。反复崩溃导致的租约过期不消耗次数。results(job_id) 按入队顺序返回两类终态字典。
- 本地验证使用 python -B -m unittest discover -s tests -p test_tsr_p0_queue.py -v。
