export async function stopTsr(id: string): Promise<boolean> {
  if (!id?.trim()) throw new Error("缺少 TSR 任务 ID");
  const response = await fetch("/api/kill", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id, module: "TSR" }),
  });
  if (!response.ok) {
    const text = (await response.text()).trim();
    let reason = "";
    try {
      const body = JSON.parse(text);
      reason = [body?.error, body?.message, body?.detail, body?.reason, body]
        .find(value => typeof value === "string" && value.trim()) || "";
    } catch {
      if (!text.startsWith("<")) reason = text.slice(0, 300);
    }
    throw new Error(`HTTP ${response.status}${reason ? " · " + reason : ""}，任务已保留`);
  }
  const data = await response.json();
  if (data?.killed === true) return true;
  if (data?.ok === true && data.accepted === true) return false;
  throw new Error(data?.error || data?.message || "服务未确认停止请求，任务已保留");
}
