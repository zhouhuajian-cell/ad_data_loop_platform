# PerceptionSim 2.0 前端（试点）

## 开发

```bash
cd frontend
npm install
npm run dev
```

## 构建

```bash
cd frontend
npm run build
```

构建产物输出到 `dashboard/v2/`，访问路径为 `/v2/`。

## 部署到生产

1. 在生产机备份 `dashboard/v2`；
2. 同步本地 `dashboard/v2/` 到 `/opt/ue5_synth/dashboard/v2/`；
3. 如修改了 `dashboard/server.py`，备份后同步并重启 dashboard；
4. 在生产执行：

```bash
/opt/ad_mining/venv/bin/python /opt/ue5_synth/tools/predeploy_check.py \
  --root /opt/ue5_synth --base http://127.0.0.1:8010
```

旧版入口 `/` 保持不变，回退入口 `/legacy/` 会重定向到旧版首页。
