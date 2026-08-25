import { useEffect, useRef, useState } from "react";
import { ArrowUp } from "@phosphor-icons/react";
import { ApiError, cancelForm, fetchHealth, sendMessage } from "../lib/api";
import type { ActionField, Health, TurnResult } from "../lib/api";
import { ActionForm } from "./ActionForm";
import { Answer } from "./Answer";
import { CitationPills, TurnFooter } from "./Meta";
import { ErrorNote } from "./ui";

type Entry =
  | { kind: "user"; text: string }
  | { kind: "bot"; turn: TurnResult }
  | { kind: "note"; text: string }
  | { kind: "error"; text: string };

// Chosen to show the three behaviours worth seeing: a grounded answer with
// sources, an agentic action that fills a form, and a question the assistant
// has to disambiguate rather than guess at.
const SUGGESTIONS = [
  "What teams are available in the club?",
  "Register me for the GenAI workshop",
  "What is the email?",
];

export default function Chat() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, busy]);

  const last = entries[entries.length - 1];
  const options = last?.kind === "bot" ? last.turn.options : [];

  // Index of the newest turn carrying a form. Only that one is interactive:
  // editing a form three messages back would silently contradict the transcript.
  const liveFormIndex = (() => {
    for (let i = entries.length - 1; i >= 0; i -= 1) {
      const entry = entries[i];
      if (entry.kind === "bot" && entry.turn.action_fields.length > 0) return i;
    }
    return -1;
  })();

  function applyFieldEdit(fields: ActionField[], state: string) {
    setEntries((prev) =>
      prev.map((entry, index) =>
        index === liveFormIndex && entry.kind === "bot"
          ? { kind: "bot", turn: { ...entry.turn, action_fields: fields, action_state: state } }
          : entry,
      ),
    );
  }

  async function discardForm() {
    if (!sessionId) return;
    await cancelForm(sessionId);
    setEntries((prev) => [
      ...prev.map((entry, index) =>
        index === liveFormIndex && entry.kind === "bot"
          ? { kind: "bot" as const, turn: { ...entry.turn, action_state: "cancelled" } }
          : entry,
      ),
      { kind: "note", text: "Form discarded. Nothing was submitted." },
    ]);
  }

  async function submit(text: string) {
    const message = text.trim();
    if (!message || busy) return;

    setEntries((prev) => [...prev, { kind: "user", text: message }]);
    setDraft("");
    setBusy(true);
    try {
      const turn = await sendMessage(message, sessionId);
      setSessionId(turn.session_id);
      setEntries((prev) => [...prev, { kind: "bot", turn }]);
    } catch (caught) {
      setEntries((prev) => [
        ...prev,
        {
          kind: "error",
          text:
            caught instanceof ApiError
              ? caught.message
              : "Could not reach the assistant. Is the backend running?",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-[calc(100dvh-3.5rem)] flex-col">
      <div className="flex-1 space-y-3 overflow-y-auto py-6">
        {entries.length === 0 && <Intro health={health} onPick={submit} />}

        {entries.map((entry, index) => {
          if (entry.kind === "user") {
            return (
              <div key={index} className="flex justify-end pt-1">
                <div className="max-w-[80%] rounded-[var(--radius-surface)] rounded-br-sm bg-accent-600 px-3.5 py-2 text-sm text-white">
                  {entry.text}
                </div>
              </div>
            );
          }

          if (entry.kind === "error") return <ErrorNote key={index} message={entry.text} />;

          if (entry.kind === "note") {
            return (
              <p key={index} className="px-1 text-[11px] text-zinc-600">
                {entry.text}
              </p>
            );
          }

          const { turn } = entry;
          return (
            <div key={index} className="flex gap-2.5 pt-1">
              <Mark refused={turn.refused} />
              <div className="min-w-0 max-w-[88%] flex-1">
                <div
                  className={[
                    "rounded-[var(--radius-surface)] rounded-bl-sm px-3.5 py-2.5",
                    turn.refused
                      ? "bg-zinc-900 ring-1 ring-inset ring-[var(--color-bad)]/25"
                      : "bg-zinc-900",
                  ].join(" ")}
                >
                  <Answer text={turn.answer} muted={turn.refused} />
                </div>

                {turn.action_fields.length > 0 && (
                  <ActionForm
                    turn={turn}
                    live={index === liveFormIndex}
                    onFieldsChanged={applyFieldEdit}
                    onCancel={discardForm}
                  />
                )}

                <CitationPills citations={turn.citations} />
                <TurnFooter turn={turn} />
              </div>
            </div>
          );
        })}

        {busy && (
          <div className="flex items-center gap-2.5 pt-1" role="status" aria-label="Thinking">
            <Mark refused={false} />
            <div className="flex gap-1 rounded-[var(--radius-surface)] bg-zinc-900 px-3.5 py-3">
              {[0, 140, 280].map((delay) => (
                <span
                  key={delay}
                  className="size-1.5 animate-bounce rounded-full bg-zinc-600"
                  style={{ animationDelay: `${delay}ms` }}
                />
              ))}
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {options.length > 0 && !busy && (
        // The assistant is waiting on a specific choice, so offer exactly those
        // choices rather than making the user retype a name it must then match.
        <div className="flex flex-wrap gap-1.5 pb-3">
          {options.map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => submit(option)}
              className="rounded-[var(--radius-control)] border border-accent-500/35 bg-accent-500/10 px-2.5 py-1.5 text-[13px] text-accent-300 transition active:scale-[0.98] hover:bg-accent-500/20"
            >
              {option}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(event) => {
          event.preventDefault();
          void submit(draft);
        }}
        className="flex items-center gap-2 border-t border-zinc-800/80 py-3"
      >
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Ask about teams, events, joining, rules"
          maxLength={2000}
          disabled={busy}
          aria-label="Message"
          className="flex-1 rounded-[var(--radius-control)] border border-zinc-800 bg-zinc-900 px-3.5 py-2.5 text-sm text-zinc-100 outline-none transition-colors placeholder:text-zinc-600 focus:border-accent-500/60 disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={busy || !draft.trim()}
          aria-label="Send message"
          className="grid size-10 shrink-0 place-items-center rounded-[var(--radius-control)] bg-accent-600 text-white transition active:scale-[0.98] hover:bg-accent-500 disabled:opacity-35"
        >
          <ArrowUp size={16} weight="bold" />
        </button>
      </form>
    </div>
  );
}

/** The four-dot club mark, reused at message scale so replies have an owner. */
function Mark({ refused }: { refused: boolean }) {
  return (
    <span
      aria-hidden
      className={[
        "mt-1 grid size-6 shrink-0 grid-cols-2 place-content-center gap-0.5 rounded-[var(--radius-control)] p-1",
        refused ? "bg-zinc-900" : "bg-zinc-900",
      ].join(" ")}
    >
      <span className="size-1 rounded-full bg-accent-500" />
      <span className="size-1 rounded-full bg-[var(--color-bad)]" />
      <span className="size-1 rounded-full bg-[var(--color-warn)]" />
      <span className="size-1 rounded-full bg-[var(--color-ok)]" />
    </span>
  );
}

function Intro({ health, onPick }: { health: Health | null; onPick: (text: string) => void }) {
  return (
    <div className="pt-10">
      <h1 className="text-2xl leading-tight tracking-tight text-zinc-100">Ask about the club.</h1>
      <p className="mt-2 max-w-[52ch] text-sm leading-relaxed text-zinc-500">
        Answers come only from the club knowledge base, with sources attached. When the
        answer is not in there, it says so instead of guessing. Ask it to register you
        for an event and you can watch the form fill in.
      </p>

      <div className="mt-6 flex flex-wrap gap-1.5">
        {SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            onClick={() => onPick(suggestion)}
            className="rounded-[var(--radius-control)] border border-zinc-800 px-2.5 py-1.5 text-[13px] text-zinc-400 transition active:scale-[0.98] hover:border-zinc-700 hover:text-zinc-200"
          >
            {suggestion}
          </button>
        ))}
      </div>

      {health && (
        <p className="tnum mt-8 text-[11px] text-zinc-600">
          {health.chunks} knowledge chunks
          {health.dense_retrieval ? ", hybrid retrieval active" : ", lexical retrieval only"}
        </p>
      )}
    </div>
  );
}
