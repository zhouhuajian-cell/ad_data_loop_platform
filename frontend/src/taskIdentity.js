/** Report metadata supplied by the job registry. Never infer it from a display name. */
export function registryId(task) {
  const id = task.screen?.task_id;
  return typeof id === "string" && id.trim() ? id.trim() : String(task.job);
}

export function registryVersion(task) {
  const version = task.screen?.runtime_version || task.version;
  return typeof version === "string" && version.trim() ? version.trim() : "未记录";
}

export function shortRegistryId(task) {
  const id = registryId(task);
  if (id.length <= 12) return id;
  return /^[0-9a-f]{32}$/i.test(id) ? id.slice(0, 10) : id.slice(-12);
}

export function registryTerms(task) {
  return [registryId(task), "#" + shortRegistryId(task), registryVersion(task)].join(" ");
}
