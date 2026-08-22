"use client";

import * as React from "react";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import type { ChatHistoryResponse, ChatMessageResponse, ChatPendingResponse, ChatQueuedResponse, ChatSessionResponse } from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const STREAMING_MESSAGE_ID = "__streaming__";
const DEFAULT_RETRY_AFTER_SECONDS = 5;

export type MentorPhase = "loading" | "unavailable" | "ready";
export type ComposerState = "idle" | "sending" | "queued";

export interface MentorChatState {
  phase: MentorPhase;
  reason: string | null;
  degradedNotice: string | null;
  messages: ChatMessageResponse[];
  composerState: ComposerState;
  error: string | null;
}

const INITIAL_STATE: MentorChatState = {
  phase: "loading",
  reason: null,
  degradedNotice: null,
  messages: [],
  composerState: "idle",
  error: null,
};

/**
 * `POST /chat/{id}/messages` streams over SSE, but it's a POST — `EventSource`
 * only does GET, so this reads the response body directly and parses the
 * `data: {...}\n\n` frames by hand (§5.5's wire format, not `stream.py`'s).
 */
async function readTokenStream(
  response: Response,
  onToken: (token: string) => void,
  onDone: (messageId: string) => void,
): Promise<void> {
  const reader = response.body?.getReader();
  if (!reader) return;
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      if (!frame.startsWith("data: ")) continue;
      const data = JSON.parse(frame.slice(6)) as { token: string; done: boolean; message_id?: string };
      if (data.done) {
        onDone(data.message_id ?? STREAMING_MESSAGE_ID);
      } else {
        onToken(data.token);
      }
    }
  }
}

/** Session bootstrap, history, and the queued-or-streamed send flow — §5.5's lock choreography, client side. */
export function useMentorChat(submissionId: string | null) {
  const token = useAuthStore((state) => state.token);
  const [state, setState] = React.useState<MentorChatState>(INITIAL_STATE);
  const sessionIdRef = React.useRef<string | null>(null);
  const cancelledRef = React.useRef(false);

  React.useEffect(
    () => () => {
      cancelledRef.current = true;
    },
    [],
  );

  React.useEffect(() => {
    if (!submissionId || !token) return;
    let cancelled = false;
    setState(INITIAL_STATE);

    api
      .post<ChatSessionResponse>(`/api/v1/chat/${submissionId}/sessions`)
      .then(async (session) => {
        if (cancelled) return;
        if (!session.available || !session.session_id) {
          setState((prev) => ({ ...prev, phase: "unavailable", reason: session.reason }));
          return;
        }
        sessionIdRef.current = session.session_id;
        const history = await api
          .get<ChatHistoryResponse>(`/api/v1/chat/${submissionId}/history`)
          .catch(() => ({ messages: [] }) as ChatHistoryResponse);
        if (cancelled) return;
        setState((prev) => ({
          ...prev,
          phase: "ready",
          degradedNotice: session.degraded_notice,
          messages: history.messages,
        }));
      })
      .catch((err) => {
        if (cancelled) return;
        setState((prev) => ({
          ...prev,
          phase: "unavailable",
          reason: err instanceof ApiError ? err.message : "The mentor couldn't be reached.",
        }));
      });

    return () => {
      cancelled = true;
    };
  }, [submissionId, token]);

  const poll = React.useCallback(
    async function loop(sessionId: string, userMessageId: string) {
      let result: ChatPendingResponse;
      try {
        result = await api.get<ChatPendingResponse>(
          `/api/v1/chat/${sessionId}/pending?message_id=${userMessageId}`,
        );
      } catch (err) {
        if (cancelledRef.current) return;
        setState((prev) => ({
          ...prev,
          composerState: "idle",
          error: err instanceof ApiError ? err.message : "Couldn't reach the mentor.",
        }));
        return;
      }
      if (cancelledRef.current) return;
      if (result.status === "ready" && result.reply) {
        setState((prev) => ({ ...prev, composerState: "idle", messages: [...prev.messages, result.reply as ChatMessageResponse] }));
        return;
      }
      setTimeout(() => {
        if (!cancelledRef.current) poll(sessionId, userMessageId);
      }, (result.retry_after ?? DEFAULT_RETRY_AFTER_SECONDS) * 1000);
    },
    [],
  );

  const sendMessage = React.useCallback(
    async (message: string) => {
      const sessionId = sessionIdRef.current;
      if (!sessionId || !submissionId || !token) return;

      const optimisticUser: ChatMessageResponse = {
        id: `local-${Date.now()}`, session_id: sessionId, role: "user", content: message,
        retrieved_chunks: null, created_at: new Date().toISOString(),
      };
      setState((prev) => ({ ...prev, composerState: "sending", error: null, messages: [...prev.messages, optimisticUser] }));

      let response: Response;
      try {
        response = await fetch(
          `${API_BASE_URL}/api/v1/chat/${submissionId}/messages?session_id=${sessionId}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
            body: JSON.stringify({ message }),
          },
        );
      } catch {
        if (!cancelledRef.current) {
          setState((prev) => ({ ...prev, composerState: "idle", error: "Couldn't reach the mentor. Check your connection." }));
        }
        return;
      }
      if (cancelledRef.current) return;

      if (response.status === 202) {
        const queued = (await response.json()) as ChatQueuedResponse;
        setState((prev) => ({ ...prev, composerState: "queued" }));
        poll(sessionId, queued.user_message_id);
        return;
      }

      if (!response.ok) {
        setState((prev) => ({ ...prev, composerState: "idle", error: "The mentor couldn't answer that. Try again." }));
        return;
      }

      setState((prev) => ({
        ...prev,
        messages: [...prev.messages, { id: STREAMING_MESSAGE_ID, session_id: sessionId, role: "assistant", content: "", retrieved_chunks: null, created_at: new Date().toISOString() }],
      }));

      await readTokenStream(
        response,
        (token_) => {
          if (cancelledRef.current) return;
          setState((prev) => ({
            ...prev,
            messages: prev.messages.map((m) => (m.id === STREAMING_MESSAGE_ID ? { ...m, content: m.content + token_ } : m)),
          }));
        },
        (messageId) => {
          if (cancelledRef.current) return;
          setState((prev) => ({
            ...prev,
            composerState: "idle",
            messages: prev.messages.map((m) => (m.id === STREAMING_MESSAGE_ID ? { ...m, id: messageId } : m)),
          }));
        },
      );
      if (cancelledRef.current) return;
      // Safety net: a connection dropped mid-stream never called `onDone` above.
      setState((prev) => (prev.composerState === "sending" ? { ...prev, composerState: "idle" } : prev));
    },
    [submissionId, token, poll],
  );

  return { ...state, sendMessage };
}
