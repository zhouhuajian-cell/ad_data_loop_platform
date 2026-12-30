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
    const identity = wrap.querySelector(".task-identity");
    if (identity) sections.add(identity);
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
    // Measure natural content, not a previously stretched table row.
    const cell = identity?.closest("td");
    if (!cell) return;
    const css = getComputedStyle(cell);
    const minRow = Math.ceil(identity.getBoundingClientRect().height +
      parseFloat(css.paddingTop) + parseFloat(css.paddingBottom) +
      parseFloat(css.borderTopWidth) + parseFloat(css.borderBottomWidth));
    if (!minRow) return;
    const count = Math.max(1, Math.floor(room / minRow));
    const row = Math.max(minRow, Math.min(minRow + 6, Math.floor(4 * room / count) / 4));
    root.style.setProperty("--tasks-center", (rect.left + rect.width / 2) + "px");
    root.style.setProperty("--tasks-row", row + "px");
    root.style.setProperty("--tasks-reserve", reserve + "px");
    root.style.setProperty("--tasks-bottom", (window.innerHeight - bottom + 10) + "px");
    setSize(count);
  }
  const changes = new MutationObserver(schedule);
  changes.observe(root, {childList:true, subtree:true});
  window.addEventListener("resize", schedule);
  measure();
  return () => {
    cancelAnimationFrame(frame);
    resize.disconnect();
    changes.disconnect();
    window.removeEventListener("resize", schedule);
  };
}
