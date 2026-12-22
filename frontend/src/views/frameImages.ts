import { onUnmounted, shallowReactive } from "vue"

// Keep only a short, in-memory window. Source frames are never written to disk.
export function useFrameImages() {
  const images = shallowReactive(new Map<string,string>())
  const failed = shallowReactive(new Set<string>())
  const active = new Map<string,AbortController>()
  const sizes = new Map<string,number>()
  let wanted = new Set<string>()
  let bytes = 0

  function drop(key:string) {
    URL.revokeObjectURL(images.get(key)!)
    images.delete(key)
    bytes -= sizes.get(key)!
    sizes.delete(key)
  }
  async function load(key:string) {
    const controller = new AbortController()
    active.set(key,controller)
    const { signal } = controller
    try {
      const response = await fetch(key,{signal,cache:"no-store"})
      if (!response.ok) throw Error("image")
      const blob = await response.blob()
      if (signal.aborted) return
      const src = URL.createObjectURL(blob)
      const image = new Image()
      image.src = src
      try { await image.decode() }
      catch (e) { URL.revokeObjectURL(src); throw e }
      if (signal.aborted) { URL.revokeObjectURL(src); return }
      images.set(key,src)
      bytes += blob.size
      sizes.set(key,blob.size)
      for (const old of images.keys()) {
        if (images.size <= 52 && bytes <= 32*1024*1024) break
        if (!wanted.has(old)) drop(old)
      }
    } catch {
      if (!signal.aborted) failed.add(key)
    } finally {
      if (active.get(key) === controller) active.delete(key)
      pump()
    }
  }
  function pump() {
    for (const key of wanted) {
      if (active.size >= 4) break
      if (!images.has(key) && !active.has(key) && !failed.has(key)) void load(key)
    }
  }
  function plan(keys:string[]) {
    wanted = new Set(keys)
    for (const [key,controller] of active) {
      if (!wanted.has(key)) { controller.abort(); active.delete(key) }
    }
    for (const key of failed) if (!wanted.has(key)) failed.delete(key)
    for (const key of wanted) {
      const src = images.get(key)
      if (src) { images.delete(key); images.set(key,src) }
    }
    pump()
  }
  function retry(key:string) { failed.delete(key); pump() }
  onUnmounted(() => { plan([]); for (const key of images.keys()) drop(key) })
  return { images, failed, plan, retry }
}
