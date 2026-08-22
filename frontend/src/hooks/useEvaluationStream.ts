"use client";

import * as React from "react";
import { useAuthStore } from "@/store/auth";
import type { AgentCompleteEventData, ProgressEventData, StreamErrorEventData, TerminalEventData, TerminalEventType } from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const _RECONNECT_MIN_MS = 1000;
const _RECONNECT_MAX_MS = 10000;

export type StreamConnectionState = "connecting" | "open" | "reconnecting";

export interface EvaluationStreamState {
  connection: StreamConnectionState;
  progressEvents: ProgressEventData[];
  agentEvents: AgentCompleteEventData[];
  terminal: { type: TerminalEventType; data: TerminalEventData } | null;
  error: StreamErrorEventData | null;
}

const INITIAL_STATE: EvaluationStreamState = {
  connection: "connecting",
  progressEvents: [],
  agentEvents: [],
  terminal: null,
  error: null,
};

/**
 * Connects directly to the backend origin (never through a Next rewrite —
 * those buffer SSE, 02-ARCHITECTURE.md §6). Auth travels as `?token=` since
 * `EventSource` can't set headers. Every event on the wire carries a
 * monotonic `seq` (server-injected per channel, `app/core/events.py`), so a
 * reconnect that replays the buffered timeline is deduped against what's
 * already rendered rather than appended a second time.
 *
 * The backend's own `error` events (stage failures such as a bad clone) are
 * not in its `TERMINAL_EVENT_TYPES` set, so the stream stays open after one.
 * This hook treats a non-recoverable `error` as terminal on the client side
 * and closes the connection itself, rather than waiting on a `failed` event
 * that never arrives for that path.
 */
export function useEvaluationStream(submissionId: string | null): EvaluationStreamState {
  const token = useAuthStore((state) => state.token);
  const [state, setState] = React.useState<EvaluationStreamState>(INITIAL_STATE);

  React.useEffect(() => {
    if (!submissionId || !token) return;

    setState(INITIAL_STATE);

    let cancelled = false;
    let source: EventSource | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectDelay = _RECONNECT_MIN_MS;
    let lastSeq = 0;
    let settled = false;

    const url = `${API_BASE_URL}/api/v1/submissions/${submissionId}/status?token=${encodeURIComponent(token)}`;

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

      // The DOM dispatches both a real connection failure AND the backend's
      // named `event: error` frames under the same type, "error" — only the
      // latter is a `MessageEvent` (carries `.data`). A native failure has
      // none, so that's the discriminator between "reconnect" and "a stage
      // actually failed."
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
        setState((prev) => ({ ...prev, error: data }));
        if (!data.recoverable) teardown();
      });

      source.addEventListener("progress", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as ProgressEventData;
        if (!acceptSeq(data.seq)) return;
        setState((prev) => ({ ...prev, progressEvents: [...prev.progressEvents, data] }));
      });

      source.addEventListener("agent_complete", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as AgentCompleteEventData;
        if (!acceptSeq(data.seq)) return;
        setState((prev) => ({ ...prev, agentEvents: [...prev.agentEvents, data] }));
      });

      (["completed", "degraded", "failed"] as const).forEach((type) => {
        source!.addEventListener(type, (event) => {
          const data = JSON.parse((event as MessageEvent).data) as TerminalEventData;
          if (!acceptSeq(data.seq)) return;
          teardown();
          setState((prev) => ({ ...prev, terminal: { type, data } }));
        });
      });
    }

    connect();

    return () => {
      cancelled = true;
      teardown();
    };
  }, [submissionId, token]);

  return state;
}
