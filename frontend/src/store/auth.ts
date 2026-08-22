"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { User } from "@/lib/types";

interface AuthState {
  token: string | null;
  user: User | null;
  setSession: (token: string, user: User) => void;
  setUser: (user: User | null) => void;
  clear: () => void;
}

// Only `token` is written to localStorage (CLAUDE.md §8: "No localStorage except
// the auth token"). `user` lives in memory only and is refetched from `/auth/me`
// on load by whatever mounts first and finds a token with no user — see AppShell,
// which reads hydration state through the persist API's own `hasHydrated()` /
// `onFinishHydration()` rather than a hand-rolled flag on this store.
export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      setSession: (token, user) => set({ token, user }),
      setUser: (user) => set({ user }),
      clear: () => set({ token: null, user: null }),
    }),
    {
      name: "evalon-auth",
      partialize: (state) => ({ token: state.token }),
    },
  ),
);
