import { useState } from "react";
import { Quotes, ShieldWarning, Warning } from "@phosphor-icons/react";
import type { Citation, ConfidenceBand, TurnResult } from "../lib/api";

/*
  Provenance UI.

  The point of this project is that the assistant can be checked, so every claim
  it makes carries the evidence beside it. One accent colour throughout; state
  colours (ok / warn / bad) appear only where they report real state.
*/

const INTENT_LABELS: Record<string, string> = {
  faq_club: "club",
  faq_team: "teams",
  faq_event: "events",
  faq_recruitment: "recruitment",
  faq_rules: "rules",
  faq_contact: "contacts",
  action_register: "registration",
  action_feedback: "feedback",
  action_status: "status check",
  smalltalk: "smalltalk",
  out_of_scope: "out of scope",
};

export function IntentChip({ intent }: { intent: string }) {
  const isAction = intent.startsWith("action_");
  return (
    <span
      className={[
        "rounded-full px-2 py-0.5 text-[11px] ring-1 ring-inset",
        isAction
          ? "bg-accent-500/10 text-accent-300 ring-accent-500/25"
          : "bg-zinc-800/70 text-zinc-400 ring-zinc-700/70",
      ].join(" ")}
      title={`Classified intent: ${intent}`}
    >
      {INTENT_LABELS[intent] ?? intent.replace(/_/g, " ")}
    </span>
  );
}

const BAND_TEXT: Record<ConfidenceBand, string> = {
  high: "text-[var(--color-ok)]",
  medium: "text-[var(--color-warn)]",
  low: "text-[var(--color-bad)]",
};

const BAND_BAR: Record<ConfidenceBand, string> = {
  high: "bg-[var(--color-ok)]",
  medium: "bg-[var(--color-warn)]",
  low: "bg-[var(--color-bad)]",
};

export function ConfidenceMeter({
  confidence,
  band,
  grounding,
}: {
  confidence: number;
  band: ConfidenceBand;
  grounding: number;
}) {
  return (
    <span
      className="inline-flex items-center gap-1.5"
      title={
        `Confidence ${(confidence * 100).toFixed(0)}%, blended from retrieval strength, ` +
        `citation validity and the model's own self-report.\n` +
        `Grounding ${grounding.toFixed(2)} is how well the knowledge base covers this question.`
      }
    >
      <span className="h-1 w-12 overflow-hidden rounded-full bg-zinc-800">
        <span
          className={`block h-full rounded-full ${BAND_BAR[band]}`}
          style={{ width: `${Math.max(5, Math.round(confidence * 100))}%` }}
        />
      </span>
      <span className={`tnum text-[11px] ${BAND_TEXT[band]}`}>
        {(confidence * 100).toFixed(0)}%
      </span>
    </span>
  );
}

export function CitationPills({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState<string | null>(null);
  if (citations.length === 0) return null;
  const active = citations.find((citation) => citation.chunk_id === open);

  return (
    <div className="mt-2 flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-1.5">
        {citations.map((citation) => (
          <button
            key={citation.chunk_id}
            type="button"
            onClick={() => setOpen(open === citation.chunk_id ? null : citation.chunk_id)}
            aria-expanded={open === citation.chunk_id}
            className={[
              "rounded-[var(--radius-control)] px-1.5 py-0.5 font-mono text-[11px] ring-1 ring-inset transition-colors active:scale-[0.98]",
              open === citation.chunk_id
                ? "bg-accent-500/20 text-accent-300 ring-accent-500/40"
                : "bg-zinc-900 text-zinc-500 ring-zinc-800 hover:text-zinc-300",
            ].join(" ")}
          >
            {citation.chunk_id}
          </button>
        ))}
      </div>
      {active && (
        // Showing the source sentence is the whole point of citing: the reader
        // can check the claim instead of trusting it.
        <blockquote className="flex gap-2 rounded-[var(--radius-surface)] border-l-2 border-accent-500/50 bg-zinc-900/70 px-3 py-2 text-[13px] text-zinc-300">
          <Quotes size={13} weight="fill" className="mt-0.5 shrink-0 text-zinc-600" />
          <span>
            {active.text}
            <span className="mt-1 block text-[11px] text-zinc-600">{active.source_label}</span>
          </span>
        </blockquote>
      )}
    </div>
  );
}

export function TurnFooter({ turn }: { turn: TurnResult }) {
  return (
    <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-zinc-600">
      <IntentChip intent={turn.intent} />

      {!turn.refused && turn.awaiting === null && (
        <ConfidenceMeter
          confidence={turn.confidence}
          band={turn.confidence_band}
          grounding={turn.grounding_score}
        />
      )}

      {turn.refused && (
        <span
          className="inline-flex items-center gap-1 text-[var(--color-bad)]"
          title="The answer was withheld because it could not be grounded in the knowledge base."
        >
          <ShieldWarning size={12} weight="bold" />
          withheld: {turn.refusal_reason?.replace(/_/g, " ")}
        </span>
      )}

      <span className="tnum" title="Round-trip time for this turn">
        {turn.latency_ms}ms
      </span>

      {turn.invalid_citations.length > 0 && (
        <span
          className="inline-flex items-center gap-1 text-[var(--color-warn)]"
          title={`The model cited chunks that were never retrieved: ${turn.invalid_citations.join(", ")}. They were discarded before you saw this.`}
        >
          <Warning size={12} weight="bold" />
          {turn.invalid_citations.length} invented citation
          {turn.invalid_citations.length === 1 ? "" : "s"} dropped
        </span>
      )}
    </div>
  );
}
