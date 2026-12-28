export async function stopTsr(id: string): Promise<boolean> {
  if (!id?.trim()) throw new Error("缺少 TSR 任务 ID");
  const response = await fetch("/api/kill", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id, module: "TSR" }),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = await response.json();
  if (data?.killed === true) return true;
  if (data?.ok === true && data.accepted === true) return false;
  throw new Error(data?.error || data?.message || "服务未确认停止请求，任务已保留");
}
