"use client";

import * as React from "react";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { User } from "@/lib/types";
import { TopBar, type TopBarProps } from "./TopBar";

/**
 * Wraps every page: top bar plus, on mount, refetches `user` from `/auth/me`
 * when a persisted token exists but `user` is null (only `token` survives a
 * reload — see `store/auth.ts`). Drops the session if the token is stale.
 */
export function AppShell({ children, hackathonContext }: { children: React.ReactNode } & TopBarProps) {
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const user = useAuthStore((state) => state.user);
  const setUser = useAuthStore((state) => state.setUser);
  const clear = useAuthStore((state) => state.clear);

  React.useEffect(() => {
    if (!hasHydrated || !token || user) return;
    let cancelled = false;

    api
      .get<User>("/api/v1/auth/me")
      .then((fetchedUser) => {
        if (!cancelled) setUser(fetchedUser);
      })
      .catch((error) => {
        if (!cancelled && error instanceof ApiError) clear();
      });

    return () => {
      cancelled = true;
    };
  }, [hasHydrated, token, user, setUser, clear]);

  return (
    <div className="min-h-screen bg-ink-0 print:bg-white">
      <TopBar hackathonContext={hackathonContext} />
      {children}
    </div>
  );
}
