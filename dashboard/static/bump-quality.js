// A separate heartbeat makes watcher failures visible even when no alerts arrive.
(() => {
  const banner = document.createElement("aside");
  banner.setAttribute("role", "alert");
  banner.style.cssText = "position:fixed;top:12px;right:18px;z-index:10000;max-width:min(420px,86vw);padding:12px 16px;background:#401c13;color:#fff4df;border:1px solid #ff9750;border-radius:8px;box-shadow:0 3px 15px #0005;font:14px/1.6 system-ui;white-space:pre-line";
  banner.hidden = true;
  const message = document.createElement("span");
  const close = document.createElement("button");
  close.textContent = "收起";
  close.style.cssText = "margin-left:12px;color:inherit;background:none;border:1px solid currentColor;border-radius:5px;cursor:pointer";
  let muted = "", until = 0;
  close.onclick = () => {
    muted = message.textContent;
    until = Date.now() + 300000;
    banner.hidden = true;
  };
  banner.append(message,close);
  document.body.append(banner);
  async function check() {
    if (!location.pathname.startsWith("/v2/cleaning")) {
      banner.hidden = true;
      return;
    }
    let lines;
    try {
      const response = await fetch("/static/bump-quality.json", {cache:"no-store", signal:AbortSignal.timeout(8000)});
      if (!response.ok) throw Error();
      const data = await response.json();
      if (!data.updated || Date.parse(response.headers.get("date"))-data.updated*1000>120000) throw Error();
      lines = data.alerts.map(a => (a.job ? "任务 "+a.job.slice(0,8)+" · " : "")+a.message);
    } catch {
      lines = ["无法获取监控心跳，请检查监控服务"];
    }
    message.textContent = "减速带扫描告警\n"+lines.join("\n");
    banner.hidden = !lines.length || (muted===message.textContent && Date.now()<until);
  }
  check();
  setInterval(check,15000);
})();
