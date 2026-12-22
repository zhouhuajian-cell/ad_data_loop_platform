export interface ScreenTiming {
  fps?: number
  elapsed_seconds?: number
  recent_fps?: number
}

export function timingText(s: ScreenTiming, scanned: number, running: boolean) {
  if (!s.fps || !Number.isFinite(s.fps)) return ""
  const seconds = Math.floor(s.elapsed_seconds ?? scanned / s.fps)
  const pad = (n: number) => String(n).padStart(2, "0")
  const clock = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60].map(pad).join(":")
  const recent = running && s.recent_fps != null ? " · 近30秒 " + s.recent_fps.toFixed(2) : ""
  return (s.elapsed_seconds == null ? "扫描约 " : "耗时 ") + clock + " · 平均 " + s.fps.toFixed(2) + recent + " 帧/秒"
}
