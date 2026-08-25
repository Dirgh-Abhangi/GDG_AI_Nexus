import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";
import { ArrowClockwise, WarningOctagon } from "@phosphor-icons/react";

/*
  Without this, one bad render anywhere in the tree gives the user a blank white
  page with no explanation and no way forward. A dashboard that reports on an
  assistant's reliability should not itself fail silently.

  Class component on purpose: React has no hook equivalent for error boundaries.
*/

type Props = { children: ReactNode };
type State = { error: Error | null };

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Unhandled UI error:", error, info.componentStack);
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div className="mx-auto max-w-xl px-4 py-20">
        <div className="flex items-start gap-3">
          <WarningOctagon
            size={20}
            weight="bold"
            className="mt-0.5 shrink-0 text-[var(--color-bad)]"
          />
          <div className="min-w-0">
            <h1 className="text-sm font-medium text-zinc-100">Something broke on this page</h1>
            <p className="mt-1 text-sm text-zinc-500">
              The rest of the app still works. Reloading usually clears it.
            </p>
            <pre className="mt-4 overflow-x-auto rounded-[var(--radius-surface)] border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-[11px] text-zinc-500">
              {error.message}
            </pre>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 inline-flex items-center gap-1.5 rounded-[var(--radius-control)] border border-zinc-800 px-2.5 py-1.5 text-xs text-zinc-300 transition active:scale-[0.98] hover:border-zinc-700"
            >
              <ArrowClockwise size={13} weight="bold" />
              Reload
            </button>
          </div>
        </div>
      </div>
    );
  }
}
