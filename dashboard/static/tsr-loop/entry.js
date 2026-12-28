(() => {
  const root = document.getElementById("app");
  if (!root) return;
  let queued = false;
  function draw(){
    queued = false;
    const bar = root.querySelector(".page-head .head-actions");
    const link = root.querySelector("#tsr-loop-entry");
    if(!/^\/v2\/(workbench|tasks|cleaning)\/?$/.test(location.pathname)){
      link?.remove();
      return;
    }
    if (!bar || link) return;
    const a = document.createElement("a");
    a.id = "tsr-loop-entry";
    a.className = "btn secondary";
    a.href = "/static/tsr-loop/index.html";
    a.textContent = "TSR 检测与仿真";
    bar.append(a);
  }
  new MutationObserver(() => {
    if (!queued) { queued = true; requestAnimationFrame(draw); }
  }).observe(root, {childList:true,subtree:true});
  draw();
})();
