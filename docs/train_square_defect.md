# 方牌合成缺陷 CPU 探针

基线 e81b4e5，Python 3.10+，本机 OpenCV 5.0.0、NumPy 2.5.2。首次实验目录为 qc3-defect/run1。复现请用未占用的子目录，父目录需存在。

```powershell
$d="$env:LOCALAPPDATA/TSR-PR/shape-1229/qc3-defect/repro"
python -B tools/train_square_defect.py train $d
python -B tools/train_square_defect.py audit $d
python -B -m unittest discover -s tests -p test_train_square_defect.py
```

每个程序素材生成八组，每组正常、波浪扭曲、左裁、旧箭头混入、上黄边各一例，共享背景、透视、曝光、尺寸和模糊参数，均经 JPEG95。种子 0–119 训练 4800 张，120–159 开发 1600 张。参考图降至目标尺寸后与候选框分别归一化，取中心及四边色差、黄色偏差和行列投影相关性共 34 维。标准化后拟合 L2 逻辑回归。只用开发集正常分数升序第 304/320 个定阈值，严格大于 0.6139097483683752 触发。按上述五类顺序分别触发 16、320、312、305、319 例，每类 320 例。开发集参与选阈值。

训练进程不读清单或目检。model.npz 和 freeze.json 落盘后独立复测，校验权重 SHA256，复用 ro_jpeg_model.py 的源码片段和远端环境，依赖其函数布局。仅在远端 CPU 单进程读取 F06 和指定原图，核对原图哈希，重建后按渲染 bbox 提取特征，仅回传摘要与数值。固定输入及 JPEG 序列摘要均匹配，逐条检查 index、原图 SHA、box、素材及 jpeg_sha 后写 audit.json。50/50 一致。

|AI 目检|触发/总数|
|---|---|
|C 误报|22/22|
|D 命中|12/13|
|U 无法判断|15/15|

唯一未触发的是 D 组 index 385。**不能作为质量门禁**。合成正常对照使用纯色背景和较小透视变化，真实渲染框可能包含背景、遮挡和融合边缘，参考图也未按真实牌面配准。探针忽略透明通道，未对照原图判断残留，可能把正常结构差异判为缺陷。单素材和相近机位的 AI 目检不能替代独立人工真值。未用复测数据调参。
