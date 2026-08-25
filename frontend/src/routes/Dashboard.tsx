import { useCallback, useEffect, useState } from "react";
import { ArrowClockwise, Question } from "@phosphor-icons/react";
import type { Dashboard as DashboardData } from "../lib/stats";
import { fetchDashboard, intentLabel, reasonLabel, relativeTime } from "../lib/stats";
import { Bar, Empty, ErrorNote, Row, Section, Skeleton, Stat, StatusDot } from "../components/ui";

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await fetchDashboard());
      setError(null);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Could not load statistics. Is the backend running?",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !data) return <LoadingState />;
  if (error && !data) return <div className="py-8"><ErrorNote message={error} onRetry={load} /></div>;
  if (!data) return null;

  const { overview, intents, actions, gaps, pool, confidence, forms } = data;
  const busiestIntent = Math.max(1, ...intents.map((row) => row.count));
  const totalConfidence = Math.max(1, confidence.reduce((sum, row) => sum + row.count, 0));

  return (
    <div className="space-y-8 pb-16">
      {error && <ErrorNote message={error} onRetry={load} />}

      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-lg font-medium text-zinc-100">Operations</h1>
          <p className="mt-0.5 text-xs text-zinc-500">
            Everything the assistant has done, and everything it could not answer.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="flex items-center gap-1.5 rounded-[var(--radius-control)] border border-zinc-800 px-2.5 py-1.5 text-xs text-zinc-400 transition active:scale-[0.98] hover:border-zinc-700 hover:text-zinc-200"
        >
          <ArrowClockwise size={13} weight="bold" className={loading ? "animate-spin" : ""} />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 gap-x-6 gap-y-6 md:grid-cols-3 lg:grid-cols-6">
        <Stat label="Sessions" value={overview.sessions} />
        <Stat
          label="Questions"
          value={overview.user_messages}
          detail={`${overview.assistant_messages} replies`}
        />
        <Stat
          label="Avg confidence"
          value={overview.avg_confidence ? `${(overview.avg_confidence * 100).toFixed(0)}%` : "n/a"}
        />
        <Stat
          label="Refusal rate"
          value={`${(overview.refusal_rate * 100).toFixed(1)}%`}
          detail={`${overview.refusals} withheld`}
          tone={overview.refusal_rate > 0.35 ? "warn" : "neutral"}
        />
        <Stat
          label="Avg latency"
          value={overview.avg_latency_ms ? `${overview.avg_latency_ms}ms` : "n/a"}
          detail={`${overview.total_tokens.toLocaleString()} tokens`}
        />
        <Stat
          label="Actions done"
          value={overview.actions_completed}
          detail={`${overview.registrations} registrations`}
        />
      </div>

      <Section
        title="What people ask about"
        hint="Assistant turns grouped by classified intent."
      >
        {intents.length === 0 ? (
          <Empty
            title="No conversations yet"
            hint="Ask the assistant something and this breakdown fills in."
          />
        ) : (
          <div className="space-y-3">
            {intents.map((row) => (
              <div key={row.intent} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5">
                <div className="flex items-baseline gap-2">
                  <span className="text-sm text-zinc-300">{intentLabel(row.intent)}</span>
                  {row.refusals > 0 && (
                    <span className="tnum text-[11px] text-[var(--color-warn)]">
                      {row.refusals} refused
                    </span>
                  )}
                </div>
                <span className="tnum text-sm text-zinc-400">{row.count}</span>
                <div className="col-span-2">
                  <Bar value={row.count} max={busiestIntent} />
                </div>
              </div>
            ))}
          </div>
        )}
      </Section>

      <Section
        title="Answer confidence"
        hint="Refusals are counted apart from low confidence. Declining to answer is a decision, not a weak answer."
      >
        <div className="flex flex-wrap gap-x-8 gap-y-4">
          {confidence.map((bucket) => (
            <div key={bucket.band} className="min-w-24">
              <div className="flex items-baseline gap-2">
                <span className="tnum text-xl text-zinc-100">{bucket.count}</span>
                <span className="text-xs text-zinc-500">
                  {((bucket.count / totalConfidence) * 100).toFixed(0)}%
                </span>
              </div>
              <div className="mt-1.5 text-xs capitalize text-zinc-400">{bucket.band}</div>
              <div className="mt-1.5 w-24">
                <Bar
                  value={bucket.count}
                  max={totalConfidence}
                  tone={bucket.band === "refused" ? "bad" : "accent"}
                />
              </div>
            </div>
          ))}
        </div>
      </Section>

      <Section
        title="Knowledge gaps"
        hint="Questions the assistant withheld an answer to. This is the list of things the club should write down."
        right={
          <span className="tnum text-xs text-zinc-500">{gaps.length} recorded</span>
        }
      >
        {gaps.length === 0 ? (
          <Empty
            title="Nothing unanswered"
            hint="Every question so far was grounded in the knowledge base."
          />
        ) : (
          <div className="divide-y divide-zinc-800/60">
            {gaps.map((gap) => (
              <Row key={gap.id}>
                <div className="grid grid-cols-[1fr_auto] items-start gap-4">
                  <div className="min-w-0">
                    <p className="truncate text-zinc-200">{gap.query}</p>
                    <p className="mt-0.5 flex items-center gap-2 text-xs text-zinc-500">
                      <Question size={12} weight="bold" className="text-zinc-600" />
                      {reasonLabel(gap.reason)}
                      {gap.top_score !== null && (
                        <span className="tnum text-zinc-600">
                          grounding {gap.top_score.toFixed(2)}
                        </span>
                      )}
                    </p>
                  </div>
                  <span className="tnum shrink-0 text-xs text-zinc-600">
                    {relativeTime(gap.created_at)}
                  </span>
                </div>
              </Row>
            ))}
          </div>
        )}
      </Section>

      <Section
        title="Forms in progress"
        hint="Conversations part-way through an action. A form sitting here means the assistant is still collecting, or the person walked away mid-flow."
        right={<span className="tnum text-xs text-zinc-500">{forms.length} open</span>}
      >
        {forms.length === 0 ? (
          <Empty
            title="No forms in progress"
            hint="Ask the assistant to register you for an event and it will appear here as it fills."
          />
        ) : (
          <div className="divide-y divide-zinc-800/60">
            {forms.map((form) => (
              <Row key={form.session_id}>
                <div className="grid grid-cols-[auto_1fr_auto] items-start gap-3">
                  <StatusDot tone={form.missing.length === 0 ? "ok" : "warn"} />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-baseline gap-x-2">
                      <span className="text-zinc-200">
                        {form.action_name.replace(/_/g, " ")}
                      </span>
                      <span className="text-xs text-zinc-500">{form.state}</span>
                      {form.missing.length > 0 && (
                        <span className="text-xs text-[var(--color-warn)]">
                          waiting on {form.missing.join(", ")}
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 truncate font-mono text-[11px] text-zinc-600">
                      {Object.entries(form.collected)
                        .map(([key, value]) => `${key}=${value}`)
                        .join("  ") || "nothing collected yet"}
                    </p>
                  </div>
                  <span className="tnum shrink-0 text-xs text-zinc-600">
                    {relativeTime(form.updated_at)}
                  </span>
                </div>
              </Row>
            ))}
          </div>
        )}
      </Section>

      <Section title="Actions taken" hint="Every registration, feedback note and lookup the assistant performed.">
        {actions.length === 0 ? (
          <Empty
            title="No actions yet"
            hint="Try asking the assistant to register you for an event."
          />
        ) : (
          <div className="divide-y divide-zinc-800/60">
            {actions.map((action) => (
              <Row key={action.id}>
                <div className="grid grid-cols-[auto_1fr_auto] items-center gap-3">
                  <StatusDot
                    tone={
                      action.status === "completed"
                        ? "ok"
                        : action.status === "failed"
                          ? "bad"
                          : "warn"
                    }
                  />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-baseline gap-x-2">
                      <span className="text-zinc-200">
                        {action.action_name.replace(/_/g, " ")}
                      </span>
                      <span className="text-xs text-zinc-500">{action.status}</span>
                      {action.result_ref && (
                        <span className="tnum text-xs text-zinc-600">#{action.result_ref}</span>
                      )}
                    </div>
                    <p className="mt-0.5 truncate font-mono text-[11px] text-zinc-600">
                      {Object.entries(action.payload)
                        .map(([key, value]) => `${key}=${value}`)
                        .join("  ") || "no fields"}
                    </p>
                  </div>
                  <span className="tnum shrink-0 text-xs text-zinc-600">
                    {relativeTime(action.created_at)}
                  </span>
                </div>
              </Row>
            ))}
          </div>
        )}
      </Section>

      <Section
        title="Model credentials"
        hint="Groq rate-limits per organisation, so keys from one account share a bucket and add no throughput."
      >
        {pool.length === 0 ? (
          <Empty
            title="No credentials recorded yet"
            hint="Health appears here once LLM_POOL is set and the assistant has made a call."
          />
        ) : (
          <div className="divide-y divide-zinc-800/60">
            {pool.map((entry) => (
              <Row key={entry.entry_id}>
                <div className="grid grid-cols-[auto_1fr_auto] items-center gap-3">
                  <StatusDot
                    tone={
                      entry.status === "healthy"
                        ? "ok"
                        : entry.status === "cooling"
                          ? "warn"
                          : "bad"
                    }
                  />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-baseline gap-x-2">
                      <span className="font-mono text-[13px] text-zinc-200">{entry.provider}</span>
                      <span className="text-xs text-zinc-500">{entry.account_label}</span>
                      <span className="text-xs text-zinc-500">{entry.status}</span>
                    </div>
                    {entry.last_error && (
                      <p className="mt-0.5 truncate text-[11px] text-zinc-600">{entry.last_error}</p>
                    )}
                  </div>
                  <div className="tnum shrink-0 text-right text-xs text-zinc-500">
                    <div>{entry.success_count} ok</div>
                    <div className="text-zinc-600">
                      {entry.rate_limit_count} limited, {entry.error_count} failed
                    </div>
                  </div>
                </div>
              </Row>
            ))}
          </div>
        )}
      </Section>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="space-y-8 pb-16">
      <Skeleton className="h-6 w-40" />
      <div className="grid grid-cols-2 gap-6 md:grid-cols-3 lg:grid-cols-6">
        {Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className="space-y-2">
            <Skeleton className="h-3 w-16" />
            <Skeleton className="h-6 w-12" />
          </div>
        ))}
      </div>
      {Array.from({ length: 3 }).map((_, index) => (
        <div key={index} className="space-y-3 border-t border-zinc-800/80 pt-5">
          <Skeleton className="h-4 w-36" />
          {Array.from({ length: 3 }).map((__, row) => (
            <Skeleton key={row} className="h-8 w-full" />
          ))}
        </div>
      ))}
    </div>
  );
}
