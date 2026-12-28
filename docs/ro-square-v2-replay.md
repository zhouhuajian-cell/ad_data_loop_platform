# 方牌 V2 隔离回放

在仓库根目录运行。真实回放由总控在合入两个新模块后执行，需要原回放环境的 SSH 和 GPU 访问权限。

```powershell
python -B tools/ro_square_v2_replay.py "私有目录"
```

私有目录中应有同一批次的 `replay570.json` 和 `multi-platform.json`。脚本沿用 `ro_square_qc.cohort`，选取 50 个主方牌目标，每个目标按原顺序对应 5 种素材。请保留历史文件，复跑时将两份输入复制到新的私有目录。不要提交输入、输出或日志。

## 数据与隔离

- 本地读取同目录的 `tsr_square_defects.py` 和 `tsr_square_qc.py`，经 SSH 标准输入发送源码和任务。远端先加载缺陷模块，再加载质检模块，二者均在内存中执行。复用 `ro_jpeg_model.remote` 的临时目录、离线设置和缓存隔离，在训练租约与推理模式内加载独立模型，核对权重路径。
- 每次核对原图 SHA-256，以种子 1229 调用原平台试验流程。原 `check_frame` 对 JPEG95 解码图执行一次。渲染框和 JPEG 字节摘要必须与历史回检一致，才可使用该次历史的匹配标志、置信度及 IoU。RC10M 沿用原阈值 0.89 和 IoU 下限 0.5，本次不重新推理 RC10M。
- 将素材文件名作为 `material`。先执行 `detect_defects`，再把缺陷列表、同次独立质检记录、独立模型及交付 BGR 图传给 `evaluate`。新结论只写入 `square_qc`，不改变原质检、RC10M 或训练资格。

## 输出与验证

校验全部 250 项的身份、顺序、JPEG 摘要、RC10M 标志及新结论格式后，独占新建 `square-v2.json`。数组每项包含 `index, sha, box, asset, attempt, jpeg_sha, status, pixel, rc10m, square_qc`。其中 `box` 为原框，`status` 与 `pixel` 为本次原质检结果。可按身份字段与历史结果对照，检查独立质检是否漂移。

本地模拟测试使用合成图和替身模块，无需连接服务器。真实模型、GPU 和新模块兼容性需另行验证。

```powershell
python -B -m unittest discover -s tests -p "test_ro_square*.py"
```
