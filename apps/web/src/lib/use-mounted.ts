"use client";

import { useSyncExternalStore } from "react";

const subscribe = () => () => undefined;

/** False during server render and hydration, true afterwards — for browser-only features. */
export function useMounted() {
  return useSyncExternalStore(subscribe, () => true, () => false);
}
