import type {TaskRow} from "./stores/tasks";
export function registryPolicy(task: TaskRow): string;
export function registryId(task: TaskRow): string;
export function registryVersion(task: TaskRow): string;
export function shortRegistryId(task: TaskRow): string;
export function registryTerms(task: TaskRow): string;
export function registryModule(task: TaskRow): string;
export function tsrModeText(task: TaskRow): string;
