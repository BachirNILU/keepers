import { useSyncExternalStore } from "react";

// State that survives switching views and reloads, for this browser tab only (sessionStorage:
// on a shared host, localStorage would be readable by other apps on the same address).
export function stored<T>(key: string, initial: T) {
  const id = `keepers.${key}`;
  let value = initial;
  try {
    const raw = sessionStorage.getItem(id);
    if (raw) value = JSON.parse(raw) as T;
  } catch {
    /* storage unavailable: keep it in memory */
  }
  const subscribers = new Set<() => void>();
  const set = (next: T | ((current: T) => T)) => {
    value = typeof next === "function" ? (next as (current: T) => T)(value) : next;
    try {
      sessionStorage.setItem(id, JSON.stringify(value));
    } catch {
      /* full or unavailable */
    }
    subscribers.forEach((notify) => notify());
  };
  const subscribe = (notify: () => void) => {
    subscribers.add(notify);
    return () => subscribers.delete(notify);
  };
  const use = () => [useSyncExternalStore(subscribe, () => value), set] as const;
  return { use, set, get: () => value };
}
