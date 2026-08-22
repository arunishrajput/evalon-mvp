"use client";

import * as React from "react";
import { useAuthStore } from "./auth";

/**
 * True once the persisted `token` has been read back from localStorage.
 * `useAuthStore.persist` doesn't exist during server rendering — guard every
 * access, and only ever resolve `true` on the client.
 */
export function useAuthHydrated(): boolean {
  const [hydrated, setHydrated] = React.useState(false);

  React.useEffect(() => {
    if (useAuthStore.persist?.hasHydrated()) {
      setHydrated(true);
      return;
    }
    return useAuthStore.persist?.onFinishHydration(() => setHydrated(true));
  }, []);

  return hydrated;
}
