"use client";

import * as React from "react";
import { useAuthStore } from "@/store/auth";
import type { Dashboard, StreamErrorEventData } from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const _RECONNECT_MIN_MS = 1000;
const _RECONNECT_MAX_MS = 10000;

export type DashboardStreamConnectionState = "connecting" | "open" | "reconnecting";

export interface DashboardStreamState {
  connection: DashboardStreamConnectionState;
  /** Latest `stats_update` payload — the live `DashboardResponse` shape verbatim. */
  stats: Dashboard | null;
  /** Bumps on every `rankings_updated` event, so a rankings page can refetch without parsing the event itself. */
  rankingsVersion: number;
  error: StreamErrorEventData | null;
}

const INITIAL_STATE: DashboardStreamState = {
  connection: "connecting",
  stats: null,
  rankingsVersion: 0,
  error: null,
};

/**
 * Same transport contract as `useEvaluationStream` (direct-to-backend,
 * `?token=`, monotonic per-channel `seq` dedup on reconnect) but against the
 * `evalon:dashboard:{id}` channel, which never emits a terminal event — it
 * stays open for the life of the page. The one named `error` event this
 * channel can emit is the auth-rejection the backend sends *before*
 * subscribing (`dashboard.py::dashboard_stream`); that always ends the
 * stream server-side, so it's treated as terminal here too, never retried.
 */
export function useDashboardStream(hackathonId: string | null): DashboardStreamState {
  const token = useAuthStore((state) => state.token);
  const [state, setState] = React.useState<DashboardStreamState>(INITIAL_STATE);

  React.useEffect(() => {
    if (!hackathonId || !token) return;

    setState(INITIAL_STATE);

    let cancelled = false;
    let source: EventSource | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectDelay = _RECONNECT_MIN_MS;
    let lastSeq = 0;
    let settled = false;

    const url = `${API_BASE_URL}/api/v1/dashboard/${hackathonId}/stream?token=${encodeURIComponent(token)}`;

    function acceptSeq(seq: number): boolean {
      if (seq <= lastSeq) return false;
      lastSeq = seq;
      return true;
    }

    function teardown() {
      settled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      source?.close();
    }

    function scheduleReconnect() {
      if (cancelled || settled) return;
      setState((prev) => ({ ...prev, connection: "reconnecting" }));
      reconnectTimer = setTimeout(() => {
        reconnectDelay = Math.min(reconnectDelay * 2, _RECONNECT_MAX_MS);
        connect();
      }, reconnectDelay);
    }

    function connect() {
      if (cancelled || settled) return;
      source?.close();
      source = new EventSource(url);

      source.onopen = () => {
        reconnectDelay = _RECONNECT_MIN_MS;
        setState((prev) => ({ ...prev, connection: "open" }));
      };

      // Same discriminator as useEvaluationStream: a real connection drop has
      // no `.data`, the backend's own named `error` frame does.
      source.addEventListener("error", (event) => {
        if (cancelled || settled) return;
        const raw = (event as MessageEvent).data as string | undefined;
        if (raw === undefined) {
          source?.close();
          scheduleReconnect();
          return;
        }
        const data = JSON.parse(raw) as StreamErrorEventData;
        if (!acceptSeq(data.seq)) return;
        teardown();
        setState((prev) => ({ ...prev, error: data }));
      });

      source.addEventListener("stats_update", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as Dashboard & { seq: number };
        if (!acceptSeq(data.seq)) return;
        setState((prev) => ({ ...prev, stats: data }));
      });

      source.addEventListener("rankings_updated", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as { seq: number };
        if (!acceptSeq(data.seq)) return;
        setState((prev) => ({ ...prev, rankingsVersion: prev.rankingsVersion + 1 }));
      });
    }

    connect();

    return () => {
      cancelled = true;
      teardown();
    };
  }, [hackathonId, token]);

  return state;
}
