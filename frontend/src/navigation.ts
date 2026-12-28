export const roads = { label: "五国道路场景", href: "/static/eu-cz-gps/index.html" };
const tsr = { label: "TSR 检测与仿真", href: "/static/tsr-loop/index.html" };

export const centers = [
  { label: "首页", icon: "home", to: "/", links: [] },
  { label: "数据中心", icon: "library", to: "/warehouse", extension: roads, links: [
    { label: "数据仓库与资产", to: "/warehouse" },
    { label: "仿真产出", to: "/warehouse?tab=sim" },
    { label: "数据集", to: "/tasks?output=1" },
  ] },
  { label: "挖掘中心", icon: "search", to: "/mining", extension: tsr, links: [
    { label: "Clip 场景挖掘", to: "/cleaning?tab=clips" },
    { label: "指定物体清洗", to: "/cleaning?tab=objects&mode=object" },
    { label: "以图搜图", to: "/cleaning?tab=objects" },
  ] },
  { label: "仿真中心", icon: "workbench", to: "/simulation", extension: tsr, links: [
    { label: "生产准备", to: "/workbench/prepare" },
    { label: "交通标牌 TSR", to: "/workbench?module=tsr" },
    { label: "目标障碍物 OBJ", to: "/workbench?module=obj" },
    { label: "道路标线 GND", to: "/workbench?module=gnd" },
    { label: "素材库", to: "/library" },
    { label: "素材工坊", to: "/studio" },
  ] },
  { label: "质量中心", icon: "check", to: "/quality", links: [
    { label: "按产出查找任务", to: "/tasks?output=1" },
    { label: "全部任务与诊断", to: "/tasks" },
  ] },
  { label: "交付中心", icon: "delivery", to: "/delivery-center", links: [
    { label: "需求工作台", to: "/requirements?from=delivery" },
    { label: "筛选产出并批量交付", to: "/tasks?output=1" },
    { label: "交付任务记录", to: "/delivery" },
  ] },
];

export const commonNav = [
  { label: "全局任务", icon: "tasks", to: "/tasks", badge: true },
  { label: "设置", icon: "settings", to: "/settings" },
];
