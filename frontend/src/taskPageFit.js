/** Keep the task list and the floating controls in the same content column. */
export function fitTaskPage(setSize) {
  const root = document.querySelector(".page.task-center");
  const wrap = root?.querySelector(".table-wrap");
  const pager = root?.querySelector(".pager");
  const scroll = root?.closest(".content");
  const header = wrap?.querySelector("thead");
  if (!root || !wrap || !pager || !header) return () => {};
  let frame = 0;
  const observed = new Set();
  const schedule = () => {
    if (!frame) frame = requestAnimationFrame(measure);
  };
  const resize = new ResizeObserver(schedule);
  function measure() {
    frame = 0;
    if (!root.isConnected) return;
    const sections = new Set([header, pager, scroll || document.documentElement]);
    for (const el of root.children) {
      if (el === wrap) break;
      sections.add(el);
    }
    for (const el of observed) {
      if (!sections.has(el)) { resize.unobserve(el); observed.delete(el); }
    }
    for (const el of sections) {
      if (!observed.has(el)) { resize.observe(el); observed.add(el); }
    }
    const rect = wrap.getBoundingClientRect();
    const content = scroll?.getBoundingClientRect();
    const bottom = Math.min(window.innerHeight, content?.bottom ?? window.innerHeight);
    const top = rect.top + (scroll?.scrollTop ?? window.scrollY);
    const reserve = pager.offsetHeight + 20;
    const chrome = wrap.offsetHeight - wrap.clientHeight + header.getBoundingClientRect().height;
    const room = Math.floor(bottom - top - reserve - chrome - 1);
    const count = Math.max(4, Math.floor(room / 38));
    const row = Math.max(38, Math.min(44, Math.floor(4 * room / count) / 4));
    root.style.setProperty("--tasks-center", (rect.left + rect.width / 2) + "px");
    root.style.setProperty("--tasks-row", row + "px");
    root.style.setProperty("--tasks-reserve", reserve + "px");
    root.style.setProperty("--tasks-bottom", (window.innerHeight - bottom + 10) + "px");
    setSize(count);
  }
  const changes = new MutationObserver(schedule);
  changes.observe(root, {childList:true});
  window.addEventListener("resize", schedule);
  measure();
  return () => {
    cancelAnimationFrame(frame);
    resize.disconnect();
    changes.disconnect();
    window.removeEventListener("resize", schedule);
  };
}
