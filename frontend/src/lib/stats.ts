// Dashboard API types. Mirrors backend/app/api/stats.py.

export type Overview = {
  sessions: number;
  messages: number;
  user_messages: number;
  assistant_messages: number;
  refusals: number;
  refusal_rate: number;
  avg_confidence: number | null;
  avg_latency_ms: number | null;
  total_tokens: number;
  actions_completed: number;
  registrations: number;
  open_gaps: number;
};

export type IntentCount = {
  intent: string;
  count: number;
  refusals: number;
  avg_confidence: number | null;
};

export type ActionRow = {
  id: number;
  action_name: string;
  status: string;
  payload: Record<string, string>;
  result_ref: string | null;
  error: string | null;
  created_at: string;
};

export type GapRow = {
  id: number;
  query: string;
  intent: string | null;
  reason: string;
  top_score: number | null;
  resolved: boolean;
  created_at: string;
};

export type PoolRow = {
  entry_id: string;
  provider: string;
  account_label: string;
  status: string;
  success_count: number;
  error_count: number;
  rate_limit_count: number;
  total_tokens: number;
  cooldown_until: string | null;
  last_used_at: string | null;
  last_error: string | null;
};

export type ConfidenceBucket = { band: string; count: number };

export type PendingFormRow = {
  session_id: string;
  action_name: string;
  state: string;
  collected: Record<string, string>;
  missing: string[];
  updated_at: string;
};

export type Dashboard = {
  overview: Overview;
  intents: IntentCount[];
  actions: ActionRow[];
  gaps: GapRow[];
  pool: PoolRow[];
  confidence: ConfidenceBucket[];
  forms: PendingFormRow[];
};

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path} failed (${response.status})`);
  return response.json() as Promise<T>;
}

export async function fetchDashboard(): Promise<Dashboard> {
  // Fetched in parallel: six small independent queries, and waiting on them
  // serially would show a loading skeleton for six round trips instead of one.
  const [overview, intents, actions, gaps, pool, confidence, forms] = await Promise.all([
    get<Overview>("/api/stats/overview"),
    get<IntentCount[]>("/api/stats/intents"),
    get<ActionRow[]>("/api/stats/actions"),
    get<GapRow[]>("/api/stats/unanswered"),
    get<PoolRow[]>("/api/stats/pool"),
    get<ConfidenceBucket[]>("/api/stats/confidence"),
    get<PendingFormRow[]>("/api/stats/forms"),
  ]);
  return { overview, intents, actions, gaps, pool, confidence, forms };
}

export function relativeTime(iso: string): string {
  const then = new Date(iso).getTime();
  const seconds = Math.round((Date.now() - then) / 1000);
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`;
  return `${Math.round(seconds / 86400)}d ago`;
}

const INTENT_LABELS: Record<string, string> = {
  faq_club: "Club facts",
  faq_team: "Teams",
  faq_event: "Events",
  faq_recruitment: "Recruitment",
  faq_rules: "Rules",
  faq_contact: "Contacts",
  action_register: "Registration",
  action_feedback: "Feedback",
  action_status: "Status check",
  smalltalk: "Smalltalk",
  out_of_scope: "Out of scope",
};

export function intentLabel(intent: string): string {
  return INTENT_LABELS[intent] ?? intent.replace(/_/g, " ");
}

const REASON_LABELS: Record<string, string> = {
  no_retrieval: "Nothing retrieved",
  model_declined: "Model declined",
  no_valid_citations: "No valid citations",
  weak_grounding: "Weak grounding",
  pipeline_error: "Pipeline error",
};

export function reasonLabel(reason: string): string {
  return REASON_LABELS[reason] ?? reason.replace(/_/g, " ");
}
