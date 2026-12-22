# 中国道路标线检索表说明

[gnd_cn_taxonomy.csv](gnd_cn_taxonomy.csv) 是平台候选词表。107 项包含物理线型、功能、道路场景、关系及质量属性，不等于国标的类别总数。国标目录和发布解读用于核对版本、颜色更新与换道线，尚未逐项核验标准全文的条文、尺寸和图号。跨版本历史样本保留采集日期和观测颜色。不得把发布年份当成照片中的实际施划版本。

## 核对依据

- [GB 5768.3-2025 官方目录](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=A9BE85F3DDD0EC531B98C84B3312E240) 和 [市场监管总局解读](https://www.samr.gov.cn/xw/sj/art/2025/art_4d9cbb4359e547d59122b95352d5fd47.html)
- [交通运输部 JTG D82—2009 第 11 章](https://xxgk.mot.gov.cn/2020/jigou/glj/202006/P020240611383749761265.pdf#page=81)
- [青岛交警对特殊道路标线的说明](https://www.qingdao.gov.cn/zwgk/xxgk/gaj/xxgkml_551/zcjd/202206/t20220629_6214729.shtml)
- [OpenLane 官方类别及可见性规范](https://github.com/OpenDriveLab/OpenLane/blob/main/anno_criterion/Lane/README.md) 对应 12 种黄白组合及左右路缘。空 ID 表示未做直接映射。路缘不能并入边缘涂线。
- [OpenLane-V2 拓扑任务](https://github.com/OpenDriveLab/OpenLane-V2/blob/master/docs/features.md) 与 [ApolloScape 车道标线分割](https://github.com/ApolloScapeAuto/dataset-api/blob/master/lane_segmentation/README.md) 可用于参考评测与标注。引用类别定义不代表获得图像、权重或商业授权。
- [ASAM OpenDRIVE 标线描述](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.9.0/specification/11_lanes/11_09_lane_road_markings.html) 可用于道路几何交换。导入前须统一参考线朝向和自车行驶方向。

## 实施边界

单个边界内部的左虚右实、车道左右边界不同、同一条线前后虚实变化应有独立字段。数据增强镜像时同时交换左右标签和色带顺序。匝道识别要验证连接关系。无方向证据时保留观测线型，避免自动判定允许通行方向。表内条目尚未自动成为模型输出或线上可选项。
