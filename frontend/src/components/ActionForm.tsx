import { useEffect, useState } from "react";
import {
  ArrowCounterClockwise,
  Check,
  CheckCircle,
  PencilSimple,
  Prohibit,
  X,
} from "@phosphor-icons/react";
import { ApiError, editField } from "../lib/api";
import type { ActionField, TurnResult } from "../lib/api";

/*
  The form the assistant is filling in, shown as it happens.

  The whole point of an agentic action is that it does something on your behalf,
  and the honest way to present that is to show what it is about to submit while
  it is still collecting. A chat transcript alone makes the user reconstruct
  four scattered answers from memory before agreeing to them.

  Rows are editable for the same reason: correcting one wrong value by talking
  ("no, my email is actually...") costs a model call and can be misheard, where
  typing it cannot. Edits go through the same validators as the conversation.
*/

type Props = {
  turn: TurnResult;
  onFieldsChanged: (fields: ActionField[], state: string) => void;
  onCancel: () => void;
  /** Older turns render read-only; only the latest form is interactive. */
  live: boolean;
};

export function ActionForm({ turn, onFieldsChanged, onCancel, live }: Props) {
  const fields = turn.action_fields;
  if (fields.length === 0) return null;

  const done = turn.action_state === "completed";
  const cancelled = turn.action_state === "cancelled";
  const confirming = turn.awaiting === "confirmation";

  const required = fields.filter((field) => field.required);
  const filled = required.filter((field) => field.filled).length;

  return (
    <div
      className={[
        "mt-2 overflow-hidden rounded-[var(--radius-surface)] border transition-colors",
        done
          ? "border-[var(--color-ok)]/35 bg-[var(--color-ok)]/[0.06]"
          : cancelled
            ? "border-zinc-800 bg-zinc-900/40"
            : "border-accent-500/25 bg-accent-500/[0.04]",
      ].join(" ")}
    >
      <Header
        title={turn.action_title ?? "Form"}
        done={done}
        cancelled={cancelled}
        confirming={confirming}
        filled={filled}
        total={required.length}
        reference={turn.action_result_ref}
      />

      <div className="divide-y divide-zinc-800/60">
        {fields.map((field) => (
          <Row
            key={field.name}
            field={field}
            sessionId={turn.session_id}
            editable={live && !done && !cancelled}
            onSaved={onFieldsChanged}
          />
        ))}
      </div>

      {live && !done && !cancelled && (
        <div className="flex items-center justify-between gap-3 border-t border-zinc-800/60 px-3 py-2">
          <span className="text-[11px] text-zinc-600">
            {confirming
              ? "Reply yes to submit, or edit a field above"
              : "Answer in chat, or type a value directly"}
          </span>
          <button
            type="button"
            onClick={onCancel}
            className="inline-flex items-center gap-1 rounded-[var(--radius-control)] px-2 py-1 text-[11px] text-zinc-500 transition active:scale-[0.98] hover:bg-zinc-800 hover:text-zinc-300"
          >
            <Prohibit size={12} weight="bold" />
            Discard
          </button>
        </div>
      )}
    </div>
  );
}

function Header({
  title,
  done,
  cancelled,
  confirming,
  filled,
  total,
  reference,
}: {
  title: string;
  done: boolean;
  cancelled: boolean;
  confirming: boolean;
  filled: number;
  total: number;
  reference: string | null;
}) {
  const status = done
    ? reference
      ? `Submitted, reference #${reference}`
      : "Submitted"
    : cancelled
      ? "Discarded"
      : confirming
        ? "Ready to submit"
        : `${filled} of ${total} collected`;

  return (
    <div className="flex items-center justify-between gap-3 px-3 py-2">
      <div className="flex min-w-0 items-center gap-2">
        {done ? (
          <CheckCircle size={14} weight="fill" className="shrink-0 text-[var(--color-ok)]" />
        ) : (
          <span className="grid size-3.5 shrink-0 place-items-center">
            <span
              className={[
                "size-1.5 rounded-full",
                cancelled ? "bg-zinc-600" : "bg-accent-400",
              ].join(" ")}
            />
          </span>
        )}
        <span className="truncate text-[13px] font-medium text-zinc-200">{title}</span>
      </div>
      <span className="tnum shrink-0 text-[11px] text-zinc-500">{status}</span>
    </div>
  );
}

function Row({
  field,
  sessionId,
  editable,
  onSaved,
}: {
  field: ActionField;
  sessionId: string;
  editable: boolean;
  onSaved: (fields: ActionField[], state: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(field.value ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!editing) setDraft(field.value ?? "");
  }, [field.value, editing]);

  async function save() {
    const value = draft.trim();
    if (!value || saving) return;
    setSaving(true);
    try {
      const form = await editField(sessionId, field.name, value);
      onSaved(form.fields, form.state);
      setEditing(false);
      setError(null);
    } catch (caught) {
      // The server ran the real validator, so its message is the useful one.
      setError(caught instanceof ApiError ? caught.message : "Could not save that value.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      className={[
        "px-3 py-2 transition-colors",
        field.active && !editing ? "bg-accent-500/[0.07]" : "",
      ].join(" ")}
    >
      <div className="flex items-center gap-3">
        <StateMark field={field} />

        <span className="w-28 shrink-0 truncate text-[12px] text-zinc-500">
          {field.label}
          {!field.required && <span className="text-zinc-700"> (optional)</span>}
        </span>

        {editing ? (
          <div className="flex min-w-0 flex-1 items-center gap-1.5">
            <input
              autoFocus
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void save();
                if (event.key === "Escape") {
                  setEditing(false);
                  setError(null);
                }
              }}
              disabled={saving}
              className="min-w-0 flex-1 rounded-[var(--radius-control)] border border-accent-500/50 bg-zinc-950 px-2 py-1 text-[13px] text-zinc-100 outline-none disabled:opacity-60"
            />
            <button
              type="button"
              onClick={() => void save()}
              disabled={saving || !draft.trim()}
              aria-label="Save"
              className="grid size-6 place-items-center rounded-[var(--radius-control)] bg-accent-600 text-white transition active:scale-95 hover:bg-accent-500 disabled:opacity-40"
            >
              <Check size={12} weight="bold" />
            </button>
            <button
              type="button"
              onClick={() => {
                setEditing(false);
                setError(null);
              }}
              aria-label="Cancel edit"
              className="grid size-6 place-items-center rounded-[var(--radius-control)] text-zinc-500 transition hover:bg-zinc-800 hover:text-zinc-300"
            >
              <X size={12} weight="bold" />
            </button>
          </div>
        ) : (
          <div className="flex min-w-0 flex-1 items-center gap-2">
            <span
              className={[
                "truncate text-[13px]",
                field.filled ? "text-zinc-100" : "text-zinc-600",
              ].join(" ")}
            >
              {field.value ?? (field.active ? "waiting for your answer" : "not yet collected")}
            </span>
            {editable && field.filled && (
              <button
                type="button"
                onClick={() => setEditing(true)}
                aria-label={`Edit ${field.label}`}
                className="ml-auto grid size-6 shrink-0 place-items-center rounded-[var(--radius-control)] text-zinc-600 transition active:scale-95 hover:bg-zinc-800 hover:text-zinc-300"
              >
                <PencilSimple size={12} weight="bold" />
              </button>
            )}
          </div>
        )}
      </div>

      {error && (
        <p className="mt-1.5 pl-[calc(0.75rem+1.5rem)] text-[11px] text-[var(--color-bad)]">
          {error}
        </p>
      )}
    </div>
  );
}

function StateMark({ field }: { field: ActionField }) {
  if (field.filled) {
    return <Check size={13} weight="bold" className="shrink-0 text-[var(--color-ok)]" />;
  }
  if (field.active) {
    return (
      <ArrowCounterClockwise
        size={13}
        weight="bold"
        className="shrink-0 text-accent-400"
        aria-label="being collected"
      />
    );
  }
  return <span className="size-[13px] shrink-0 rounded-full border border-zinc-700" />;
}
