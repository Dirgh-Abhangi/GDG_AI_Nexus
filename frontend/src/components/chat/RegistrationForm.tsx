import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, Trash2, User } from "lucide-react";
import { ApiError, cancelForm, editField } from "../../lib/api";
import type { ActionField, PendingForm } from "../../lib/api";

/*
  The real form, beside the conversation.

  The chat bubble can only ever narrate a form ("what name should I put on
  it?"). This is the artefact itself: the same `pending_actions` row the backend
  will submit, rendered as fields you can read and correct. Watching it fill as
  you talk is the difference between believing the assistant understood you and
  seeing that it did.

  Two rules carried over from the backend, because breaking either would make
  the panel a lie:

  - Every edit goes through PATCH, so a value typed here runs the same slot
    validator as one the model extracted. The form is a different door into the
    same room, not a way around the lock.
  - Editing a confirmed form re-opens it. The backend drops the state back to
    `collecting` on its own; this panel just shows what comes back, so a user
    can never approve one thing and have another submitted.
*/

type Provenance = "profile" | "asking" | "agent" | "empty";

function provenanceOf(
  field: ActionField,
  facts: Record<string, string>,
): Provenance {
  if (field.active) return "asking";
  if (!field.filled) return "empty";
  // The backend normalises as it stores, so compare loosely: the profile says
  // "3" and the form displays "3rd year", and both are the same fact.
  const known = facts[field.name];
  if (known && field.value && field.value.toLowerCase().includes(known.toLowerCase())) {
    return "profile";
  }
  return "agent";
}

const PROVENANCE_LABEL: Record<Provenance, string> = {
  profile: "From your profile",
  asking: "DevBot is asking",
  agent: "Filled by DevBot",
  empty: "Not yet known",
};

const PROVENANCE_STYLE: Record<Provenance, string> = {
  profile: "bg-emerald-50 text-emerald-700",
  asking: "bg-blue-50 text-blue-700",
  agent: "bg-zinc-100 text-zinc-600",
  empty: "bg-zinc-50 text-zinc-400",
};

interface RegistrationFormProps {
  sessionId: string;
  form: PendingForm;
  facts: Record<string, string>;
  onChanged: (form: PendingForm) => void;
  onCancelled: () => void;
}

export const RegistrationForm: React.FC<RegistrationFormProps> = ({
  sessionId,
  form,
  facts,
  onChanged,
  onCancelled,
}) => {
  // Local text state so typing is not fought by the server value arriving
  // mid-keystroke. Re-seeded whenever the form itself changes.
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    setDrafts(
      Object.fromEntries(form.fields.map((field) => [field.name, field.value ?? ""])),
    );
    setErrors({});
  }, [form]);

  const settled = form.state === "completed" || form.state === "cancelled";
  const filled = form.fields.filter((field) => field.filled).length;
  const progress = form.fields.length ? (filled / form.fields.length) * 100 : 0;

  // `raw` is passed by the select, whose new value is not in `drafts` yet on
  // the tick the change fires. Text inputs commit on blur, by which time it is.
  const commit = async (field: ActionField, raw?: string) => {
    const next = (raw ?? drafts[field.name] ?? "").trim();
    if (next === (field.value ?? "") || settled) return;

    if (!next) {
      // Clearing a field is not an edit the backend models; PATCH requires a
      // value. Snap back rather than sending something it will reject.
      setDrafts((prev) => ({ ...prev, [field.name]: field.value ?? "" }));
      return;
    }

    setSaving(field.name);
    setErrors((prev) => ({ ...prev, [field.name]: "" }));
    try {
      onChanged(await editField(sessionId, field.name, next));
    } catch (caught) {
      const message =
        caught instanceof ApiError ? caught.message : "Could not save that value.";
      setErrors((prev) => ({ ...prev, [field.name]: message }));
      setDrafts((prev) => ({ ...prev, [field.name]: field.value ?? "" }));
    } finally {
      setSaving(null);
    }
  };

  const discard = async () => {
    try {
      await cancelForm(sessionId);
    } catch {
      // A 404 means the form was already gone -- cancelled in conversation, or
      // discarded in another tab. The panel should still close, and swallowing
      // it here is what stops that becoming an unhandled rejection.
    }
    onCancelled();
  };

  return (
    <aside className="hidden w-80 shrink-0 flex-col border-l border-zinc-200 bg-zinc-50/60 lg:flex xl:w-96">
      <header className="shrink-0 border-b border-zinc-200 bg-white px-5 py-4">
        <div className="flex items-center justify-between">
          <div className="min-w-0">
            <p className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
              Live form
            </p>
            <h3 className="truncate text-sm font-bold text-zinc-900">
              {form.action_title}
            </h3>
          </div>
          <span
            className={`shrink-0 rounded-full px-2 py-1 text-[10px] font-bold ${
              form.state === "completed"
                ? "bg-emerald-50 text-emerald-700"
                : form.state === "awaiting_confirmation"
                  ? "bg-amber-50 text-amber-700"
                  : "bg-blue-50 text-blue-700"
            }`}
          >
            {form.state.replace(/_/g, " ")}
          </span>
        </div>

        <div className="mt-3 flex items-center gap-2">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-100">
            <div
              className="h-full rounded-full bg-blue-600 transition-[width] duration-500"
              style={{ width: `${progress}%` }}
            />
          </div>
          <span className="font-mono text-[10px] text-zinc-500">
            {filled}/{form.fields.length}
          </span>
        </div>
      </header>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        {form.fields.map((field) => {
          const provenance = provenanceOf(field, facts);
          const error = errors[field.name];

          return (
            <div key={field.name}>
              <div className="mb-1.5 flex items-center justify-between gap-2">
                <label
                  htmlFor={`form-${field.name}`}
                  className="text-[11px] font-semibold text-zinc-700"
                >
                  {field.label}
                  {!field.required && (
                    <span className="ml-1 font-normal text-zinc-400">optional</span>
                  )}
                </label>
                <span
                  className={`flex shrink-0 items-center gap-1 rounded-full px-1.5 py-0.5 text-[9px] font-medium ${PROVENANCE_STYLE[provenance]}`}
                >
                  {provenance === "profile" && <User className="h-2.5 w-2.5" />}
                  {PROVENANCE_LABEL[provenance]}
                </span>
              </div>

              {field.options.length > 0 ? (
                <select
                  id={`form-${field.name}`}
                  disabled={settled || saving === field.name}
                  value={drafts[field.name] ?? ""}
                  onChange={(event) => {
                    setDrafts((prev) => ({
                      ...prev,
                      [field.name]: event.target.value,
                    }));
                    void commit(field, event.target.value);
                  }}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs text-zinc-900 outline-none focus:border-blue-500 disabled:bg-zinc-50 disabled:text-zinc-400"
                >
                  <option value="">Not set</option>
                  {field.options.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              ) : (
                <div className="relative">
                  <input
                    id={`form-${field.name}`}
                    disabled={settled}
                    value={drafts[field.name] ?? ""}
                    placeholder={field.active ? "DevBot is asking for this" : "Not set"}
                    onChange={(event) =>
                      setDrafts((prev) => ({
                        ...prev,
                        [field.name]: event.target.value,
                      }))
                    }
                    onBlur={() => void commit(field)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") event.currentTarget.blur();
                    }}
                    className={`w-full rounded-xl border bg-white px-3 py-2 text-xs text-zinc-900 outline-none transition placeholder:text-zinc-300 disabled:bg-zinc-50 disabled:text-zinc-500 ${
                      error
                        ? "border-red-300 focus:border-red-500"
                        : field.active
                          ? "border-blue-300 focus:border-blue-500"
                          : "border-zinc-200 focus:border-blue-500"
                    }`}
                  />
                  {saving === field.name && (
                    <Loader2 className="absolute right-2.5 top-2.5 h-3.5 w-3.5 animate-spin text-blue-500" />
                  )}
                </div>
              )}

              {error && (
                <p className="mt-1 flex items-start gap-1 text-[10px] text-red-600">
                  <AlertCircle className="mt-px h-3 w-3 shrink-0" />
                  <span>{error}</span>
                </p>
              )}
            </div>
          );
        })}
      </div>

      <footer className="shrink-0 border-t border-zinc-200 bg-white px-5 py-3">
        {form.state === "completed" ? (
          <p className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Submitted. Nothing further is needed.
          </p>
        ) : (
          <>
            <p className="mb-2 text-[10px] leading-relaxed text-zinc-500">
              Nothing is submitted until you confirm in the chat. Editing a field
              here re-opens the form for confirmation.
            </p>
            <button
              type="button"
              onClick={() => void discard()}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-zinc-200 py-2 text-[11px] font-semibold text-zinc-600 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600 active:scale-[0.98]"
            >
              <Trash2 className="h-3 w-3" />
              Discard form
            </button>
          </>
        )}
      </footer>
    </aside>
  );
};
