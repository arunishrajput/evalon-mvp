import { useAuthStore } from "@/store/auth";
import type { ApiErrorBody } from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

/**
 * Every `error_code` the backend can raise (`app/core/exceptions.py`), mapped to
 * one human-readable string. This is the single place that mapping happens —
 * components never branch on `error_code` themselves. Voice per design system §11:
 * plain verbs, names the problem, never apologizes.
 */
const ERROR_MESSAGES: Record<string, string> = {
  evalon_error: "Something went wrong. Try again.",
  invalid_credentials: "That email or password is incorrect.",
  inactive_user: "This account is inactive. Contact your organizer.",
  email_already_exists: "An account with that email already exists.",
  permission_denied: "You don't have permission to do that.",
  not_found: "That couldn't be found.",
  invalid_status_transition: "That status change isn't allowed from here.",
  invalid_criteria_weights: "Judging criteria weights must sum to 1.0 before saving.",
  already_joined: "You've already joined this hackathon.",
  model_unavailable: "The model host is unreachable. Scored from static analysis.",
  repository_too_large: "That repository is too large to evaluate.",
  clone_failed: "Evalon couldn't clone that repository.",
  evaluation_failed: "Evaluation couldn't complete. An organizer can retry.",
  invalid_repository_url: "That doesn't look like a valid GitHub repository URL.",
  repository_not_accessible:
    "That repository is private or doesn't exist. Evalon can only read public repositories.",
  hackathon_not_active: "This hackathon isn't accepting submissions right now.",
  not_joined: "Join this hackathon before submitting.",
  already_submitted: "You've already submitted to this hackathon.",
  submission_not_deletable: "This submission can no longer be deleted.",
  hackathon_not_ready_to_finalize: "Rankings can't be finalized yet — some evaluations are still in progress.",
  rankings_already_finalized: "Rankings are already finalized and can no longer be reordered.",
  invalid_ranking_reorder: "That reorder didn't include every ranked submission exactly once.",
  validation_error: "Check the highlighted fields and try again.",
  http_error: "That request couldn't be completed.",
  network_error: "Evalon couldn't reach the server. Check your connection and try again.",
};

export class ApiError extends Error {
  readonly errorCode: string;
  readonly status: number;

  constructor(message: string, errorCode: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.errorCode = errorCode;
    this.status = status;
  }
}

function messageFor(body: Partial<ApiErrorBody> | null): { message: string; code: string } {
  const code = body?.error_code ?? "http_error";
  const message = ERROR_MESSAGES[code] ?? body?.detail ?? ERROR_MESSAGES.evalon_error;
  return { message, code };
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  /** Attach the stored bearer token. Default true. */
  auth?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, auth = true, headers, ...rest } = options;
  const token = auth ? useAuthStore.getState().token : null;

  const finalHeaders: HeadersInit = {
    ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...headers,
  };

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers: finalHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(ERROR_MESSAGES.network_error, "network_error", 0);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const data = contentType.includes("application/json") ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    const { message, code } = messageFor(data);
    throw new ApiError(message, code, response.status);
  }

  return data as T;
}

export const api = {
  get: <T>(path: string, options?: RequestOptions) => request<T>(path, { ...options, method: "GET" }),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, { ...options, method: "POST", body }),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, { ...options, method: "PATCH", body }),
  put: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, { ...options, method: "PUT", body }),
  delete: <T>(path: string, options?: RequestOptions) => request<T>(path, { ...options, method: "DELETE" }),
};
