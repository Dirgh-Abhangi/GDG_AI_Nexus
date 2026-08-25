import type { ReactNode } from "react";

/*
  Shared primitives for both surfaces.

  At dashboard density the rule is: hairlines and whitespace separate data, not
  nested card boxes. A metric wrapped in a bordered rounded box costs 24px of
  chrome to communicate nothing, and eight of them in a row read as a toy.
*/

export function Section({
  title,
  hint,
  right,
  children,
}: {
  title: string;
  hint?: string;
  right?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="border-t border-zinc-800/80 pt-5">
      <div className="mb-4 flex items-baseline justify-between gap-4">
        <div>
          <h2 className="text-sm font-medium text-zinc-200">{title}</h2>
          {hint && <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

export function Stat({
  label,
  value,
  detail,
  tone = "neutral",
}: {
  label: string;
  value: string | number;
  detail?: string;
  tone?: "neutral" | "ok" | "warn" | "bad";
}) {
  const toneClass = {
    neutral: "text-zinc-100",
    ok: "text-[var(--color-ok)]",
    warn: "text-[var(--color-warn)]",
    bad: "text-[var(--color-bad)]",
  }[tone];

  return (
    <div className="min-w-0">
      <div className="text-xs text-zinc-500">{label}</div>
      <div className={`tnum mt-1 text-2xl leading-none ${toneClass}`}>{value}</div>
      {detail && <div className="mt-1.5 truncate text-xs text-zinc-600">{detail}</div>}
    </div>
  );
}

/*
  A status dot conveys real state (healthy / cooling / dead, ok / failed) and is
  never used as decoration next to a label. It carries a text equivalent beside
  it so colour is not the only channel.
*/
export function StatusDot({ tone }: { tone: "ok" | "warn" | "bad" | "idle" }) {
  const color = {
    ok: "bg-[var(--color-ok)]",
    warn: "bg-[var(--color-warn)]",
    bad: "bg-[var(--color-bad)]",
    idle: "bg-zinc-600",
  }[tone];
  return <span className={`inline-block size-1.5 shrink-0 rounded-full ${color}`} />;
}

export function Bar({
  value,
  max,
  tone = "accent",
}: {
  value: number;
  max: number;
  tone?: "accent" | "bad";
}) {
  const pct = max > 0 ? Math.max(2, Math.round((value / max) * 100)) : 0;
  const color = tone === "bad" ? "bg-[var(--color-bad)]" : "bg-accent-500";
  return (
    <div className="h-1 w-full overflow-hidden rounded-full bg-zinc-800">
      <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Empty({ title, hint }: { title: string; hint: string }) {
  return (
    <div className="rounded-[var(--radius-surface)] border border-dashed border-zinc-800 px-5 py-8 text-center">
      <p className="text-sm text-zinc-400">{title}</p>
      <p className="mx-auto mt-1 max-w-[46ch] text-xs text-zinc-600">{hint}</p>
    </div>
  );
}

/* Skeletons mirror the shape of the real content so the layout does not jump. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded bg-zinc-800/70 ${className}`} />;
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-surface)] border border-[var(--color-bad)]/30 bg-[var(--color-bad)]/10 px-4 py-3">
      <p className="text-sm text-red-200">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-[var(--radius-control)] border border-red-400/30 px-3 py-1 text-xs text-red-200 transition active:scale-[0.98] hover:bg-red-400/10"
        >
          Try again
        </button>
      )}
    </div>
  );
}

export function Row({ children }: { children: ReactNode }) {
  return (
    <div className="grid items-center gap-3 px-1 py-2.5 text-sm transition-colors hover:bg-zinc-900/50">
      {children}
    </div>
  );
}
