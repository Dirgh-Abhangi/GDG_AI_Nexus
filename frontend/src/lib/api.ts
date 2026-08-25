// Mirrors backend/app/agent/schemas.py TurnResult. Kept as a hand-written type
// rather than generated: it is small, and a compile error here is a useful early
// warning that the API contract moved.

export type ConfidenceBand = "high" | "medium" | "low";

export type Citation = {
  chunk_id: string;
  source_label: string;
  text: string;
};

export type ActionField = {
  name: string;
  label: string;
  value: string | null;
  filled: boolean;
  required: boolean;
  /** The field the assistant is asking about right now. */
  active: boolean;
  options: string[];
};

export type PendingForm = {
  session_id: string;
  action_name: string;
  action_title: string;
  state: string;
  fields: ActionField[];
  complete: boolean;
};

export type TurnResult = {
  session_id: string;
  message_id: number | null;
  answer: string;
  intent: string;
  standalone_query: string;
  confidence: number;
  confidence_band: ConfidenceBand;
  grounding_score: number;
  citations: Citation[];
  refused: boolean;
  refusal_reason: string | null;
  invalid_citations: string[];
  action_name: string | null;
  action_title: string | null;
  action_state: string | null;
  action_fields: ActionField[];
  action_result_ref: string | null;
  awaiting: "slot" | "confirmation" | "clarification" | null;
  options: string[];
  dense_used: boolean;
  degraded_reason: string | null;
  latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  provider: string | null;
  pool_entry_id: string | null;
};

export type Health = {
  status: string;
  chunks: number;
  embedded_chunks: number;
  dense_retrieval: boolean;
  pool_entries: number;
  providers: string[];
};

export class ApiError extends Error {
  // Declared as a plain field rather than a constructor parameter property,
  // which this tsconfig's `erasableSyntaxOnly` disallows.
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });

  if (!response.ok) {
    // FastAPI puts a human-readable reason in `detail` for the cases we raise
    // deliberately (no credentials, pool exhausted). Surfacing it verbatim is
    // far more useful than "request failed".
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
      else if (Array.isArray(body?.detail)) detail = body.detail[0]?.msg ?? detail;
    } catch {
      /* non-JSON error body; keep the generic message */
    }
    throw new ApiError(detail, response.status);
  }

  return response.json() as Promise<T>;
}

export function sendMessage(message: string, sessionId: string | null) {
  return request<TurnResult>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message, session_id: sessionId }),
  });
}

export function fetchHealth() {
  return request<Health>("/api/health");
}

/** Correct one field without re-explaining it in conversation. */
export function editField(sessionId: string, field: string, value: string) {
  return request<PendingForm>(`/api/actions/${sessionId}/fields/${field}`, {
    method: "PATCH",
    body: JSON.stringify({ value }),
  });
}

export function cancelForm(sessionId: string) {
  return fetch(`/api/actions/${sessionId}`, { method: "DELETE" });
}

export type SessionStart = {
  session_id: string;
  facts: Record<string, string>;
  accepted: string[];
  ignored: string[];
};

/**
 * Open a session already knowing who is asking.
 *
 * The facts land in the same store the assistant writes to when someone
 * mentions something in passing, so the slot machine pre-fills from a profile
 * and from conversation through one code path.
 */
export function startSession(facts: Record<string, string>, sessionId?: string | null) {
  return request<SessionStart>("/api/sessions", {
    method: "POST",
    body: JSON.stringify({ facts, session_id: sessionId ?? null }),
  });
}
