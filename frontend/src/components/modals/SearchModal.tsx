import React, { useState, useEffect, useRef } from "react";
import { Search, X, Trophy, Calendar, ArrowRight } from "lucide-react";
import { GDG_EVENTS, NOTABLE_MOVERS, DEVBOT_PRESET_QUESTIONS } from "../../data/gdgData";
import { BotLogo } from "../common/BotLogo";

interface SearchModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectAction: (type: string, payload?: any) => void;
}

export const SearchModal: React.FC<SearchModalProps> = ({
  isOpen,
  onClose,
  onSelectAction,
}) => {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [isOpen]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && (e.key === "k" || e.key === "f")) {
        e.preventDefault();
        if (isOpen) onClose();
        else onSelectAction("open_search");
      }
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose, onSelectAction]);

  if (!isOpen) return null;

  const handleCloseModal = () => {
    setQuery("");
    onClose();
  };

  const filteredEvents = GDG_EVENTS.filter(
    (e) =>
      e.title.toLowerCase().includes(query.toLowerCase()) ||
      e.track.toLowerCase().includes(query.toLowerCase())
  );

  const filteredTeams = NOTABLE_MOVERS.filter(
    (m) =>
      m.name.toLowerCase().includes(query.toLowerCase()) ||
      m.track.toLowerCase().includes(query.toLowerCase())
  );

  const filteredPrompts = DEVBOT_PRESET_QUESTIONS.filter(
    (p) =>
      p.title.toLowerCase().includes(query.toLowerCase()) ||
      p.category.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-zinc-950/40 p-4 pt-20 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-xl overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-2xl animate-in zoom-in-95">
        {/* Search Input Bar */}
        <div className="flex items-center gap-3 border-b border-zinc-100 px-4 py-3">
          <Search className="h-4 w-4 text-zinc-400 shrink-0" />
          <input
            ref={inputRef}
            type="text"
            placeholder="Search teams, events, tracks, or ask <DevNexus />..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 bg-transparent text-sm text-zinc-900 placeholder-zinc-400 focus:outline-none"
          />
          <kbd className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-mono text-zinc-500">
            ESC
          </kbd>
          <button
            onClick={handleCloseModal}
            className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Results Container */}
        <div className="max-h-96 overflow-y-auto p-3 space-y-4 text-xs">
          {/* Quick DevNexus Query suggestions */}
          <div>
            <span className="px-2 text-[10px] font-bold uppercase tracking-wider text-zinc-400 flex items-center gap-1.5">
              <BotLogo size="xs" />
              <span>Ask &lt;DevNexus /&gt;</span>
            </span>
            <div className="mt-1 space-y-1">
              {filteredPrompts.slice(0, 3).map((p, idx) => (
                <button
                  key={idx}
                  onClick={() => {
                    onSelectAction("chat_prompt", p.query);
                    handleCloseModal();
                  }}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left hover:bg-blue-50 text-zinc-800 hover:text-blue-700 transition"
                >
                  <div className="flex items-center gap-2.5">
                    <BotLogo size="xs" />
                    <span>{p.title}</span>
                  </div>
                  <ArrowRight className="h-3 w-3 text-zinc-400" />
                </button>
              ))}
            </div>
          </div>

          {/* Hackathon Teams */}
          {filteredTeams.length > 0 && (
            <div>
              <span className="px-2 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                Squads & Hackathon Teams
              </span>
              <div className="mt-1 space-y-1">
                {filteredTeams.map((m) => (
                  <button
                    key={m.id}
                    onClick={() => {
                      onSelectAction("view_team", m);
                      handleCloseModal();
                    }}
                    className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left hover:bg-zinc-50 transition"
                  >
                    <div className="flex items-center gap-2.5">
                      <Trophy className="h-3.5 w-3.5 text-amber-500 shrink-0" />
                      <div>
                        <p className="font-bold text-zinc-900">{m.name}</p>
                        <p className="text-[10px] text-zinc-400">{m.track} • Rank #{m.rank}</p>
                      </div>
                    </div>
                    <span className="font-mono font-bold text-zinc-700">{m.points} pts</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Events */}
          {filteredEvents.length > 0 && (
            <div>
              <span className="px-2 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                Upcoming Events
              </span>
              <div className="mt-1 space-y-1">
                {filteredEvents.map((e) => (
                  <button
                    key={e.id}
                    onClick={() => {
                      onSelectAction("view_event", e);
                      handleCloseModal();
                    }}
                    className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left hover:bg-zinc-50 transition"
                  >
                    <div className="flex items-center gap-2.5">
                      <Calendar className="h-3.5 w-3.5 text-blue-500 shrink-0" />
                      <div>
                        <p className="font-bold text-zinc-900">{e.title}</p>
                        <p className="text-[10px] text-zinc-400">{e.date} • {e.location}</p>
                      </div>
                    </div>
                    <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                      {e.category}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
