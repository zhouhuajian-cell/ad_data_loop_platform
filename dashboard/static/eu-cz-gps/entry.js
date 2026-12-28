// Keep this optional report independent of existing Vite bundle versions.
(() => {
  const mount = document.getElementById("app");
  if (!mount) return;
  let pending = false;
  function update() {
    pending = false;
    const heading = mount.querySelector(".page-head h1");
    const visible = /^\/v2\/(tasks|cleaning)\/?$/.test(location.pathname)
      && ["任务中心", "数据清洗"].includes(heading?.textContent.trim());
    const old = mount.querySelector("#eu-cz-road-report");
    if (!visible) { old?.remove(); return; }
    const actions = heading.closest(".page-head")?.querySelector(".head-actions");
    if (!actions || old) return;
    const link = document.createElement("a");
    link.id = "eu-cz-road-report";
    link.href = "/static/eu-cz-gps/index.html";
    link.className = "btn secondary";
    link.textContent = "五国道路场景";
    actions.appendChild(link);
  }
  new MutationObserver(() => {
    if (!pending) { pending = true; requestAnimationFrame(update); }
  }).observe(mount, {childList:true,subtree:true});
  update();
})();
