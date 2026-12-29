# RC15 奥捷 2M 道路盲抽

2026-12-29 · 固定种子 2026122915。全程未使用模型挑图，未因图上有牌或无牌筛选。结果在服务器本地 /data/models/tsr_sign_global/runs/rc15-20261229/road，原图与逐帧清单不入仓。

## 采样和证据边界

|文件|实测|允许用途|
|---|---|---|
|manifest.jsonl|AT 60 张来自 4 条录制，CZ 60 张来自 5 条录制。原 JPG 均为 1920×1080，最小组内采样间距分别 120.001、179 秒|时间段隔离诊断|
|supplement/manifest.jsonl|CZ 的 chunk_0182 和 chunk_1226 各 30 个 UUID，各取一帧|不同传感器诊断|
|supplement-at/manifest.jsonl|AT 的 chunk_0170、chunk_0171、chunk_0172 各 20 个 UUID，各取一帧|不同传感器诊断|
|recording_audit.jsonl|四组共 240 张，来源和像素不重复，最小 256 位差值哈希汉明距离 39|按 SHA 连接所有清单，最终用途以此表为准|

主样本只取 logs_new 的 018_LYNK01-001/overseas/Europe，2M 前视录制拆出的原始 JPEG。用 RC11 既有排重时钟和摘要表过滤历史 GT、RC10 数据、原生实采、开发面板和车队清单，再加入 RC11 补充盲抽和 RC8 两轮 road 的时间与摘要。先估算片段时间窗，读取候选片段的真实文件名时间，再按与历史样本的最大间距选帧。AT 与历史采样最小间隔 120.294 秒，CZ 只有 3 张超过 120 秒，其余 57 张超过 60 秒，最小为 75.500 秒。AT 的 0902 和 0903 原目录标为 BEV 不可用，未假定姿态和标定可靠。

早期清单的 independent_recording 只检查历史已知录制名及时间间距。**最终核对以 recording_audit.jsonl 为准。** 按长录制文件名推算起止范围，九条录制均与训练 GT 时间重合。首轮 120 张无法证明路线独立。追加源取 /mnt/done_data/28_overseas/Europe 下的 img_ori/camera_front_wide_120fov，两个国家总共 120 个 UUID。部分时间戳重复或疑似重置，按 chunk 分报，不能凭 UUID 推断独立路线或真实采集时钟。四组均未验证为人工真值，不能用于训练或独立上线验收。标注未知的帧不能当作空帧。

## 复现

须使用全新隔离副本，目录中已有结果时不重新生成。服务器本地输出必须为 NVMe，确认无符号链接。原始实验的代码以路由常量 OUT 指定输出路径。复现实验可在独立副本中设置同样的目录布局。运行前在 CPU 环境将 HOME、TMPDIR、XDG_CACHE_HOME 均重定向到本地工作目录，限制计算线程和库缓存。在独立挂载命名空间内依次执行以下命令，前置步骤失败就退出。无写权限探测，两个网盘都不能写入。

```bash
unshare --mount --propagation private -- bash -eu <<'ISOLATED'
for root in /mnt/logs_new /mnt/done_data; do
  mount --bind "$root" "$root"
  mount -o remount,bind,ro "$root"
done
export HOME="$PWD" TMPDIR="$PWD" XDG_CACHE_HOME="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
V=/opt/ad_mining/venv/bin/python
"$V" -B rc15_road.py
"$V" -B rc15_road_draw.py preview
"$V" -B rc15_road_draw.py draw
"$V" -B rc15_road_extra.py CZ
"$V" -B rc15_road_extra.py AT
"$V" -B rc15_road_audit.py
ISOLATED
```

首轮和追加组在生成时回读每张图片的 SHA256。审计脚本再校验文件、解码像素、历史摘要、时间与长录制关系。首轮和 CZ 补充清单进入后续脚本前固定版本。文件 SHA256 分别如下。

- 初始 `020e73c0510d89d9e4f88bcf7e10e72deff064e79239557ba3d8454f33c50f5d`
- CZ 追加 `8c0245a8e0911ad1004ba3ec0ce0a37290e2eaf9ed3de5c7b8587e098927660d`
- AT 追加 `7d3e47b052de101743467a3e76942957d74937eb2603b29fb7d1a4872ebafb4f`
- 审计 `b3b55daca1dddea086a4e3cad75494dc349739a8fe55f9792a52b3ff212e2737`
