import React, { useState } from "react";
import {
  Clock,
  MapPin,
  Users,
  ArrowRight,
  CheckCircle2,
  Trophy,
  Search,
  Video,
  FileCode2,
  CalendarCheck,
  Calendar
} from "lucide-react";
import { GDG_EVENTS } from "../../data/gdgData";
import type { GDGEvent } from "../../data/gdgData";
import confetti from "canvas-confetti";
import { BotLogo } from "../common/BotLogo";

interface EventsCalendarProps {
  onSelectEvent?: (event: GDGEvent) => void;
  onOpenChatWithPrompt?: (prompt: string) => void;
}

export const EventsCalendar: React.FC<EventsCalendarProps> = ({
  onOpenChatWithPrompt,
}) => {
  const [statusFilter, setStatusFilter] = useState<"all" | "Upcoming" | "Completed">("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [rsvpdEvents, setRsvpdEvents] = useState<string[]>([]);

  const handleRsvp = (eventId: string) => {
    confetti({
      particleCount: 90,
      spread: 60,
      origin: { y: 0.5 },
      colors: ["#4285F4", "#EA4335", "#FBBC05", "#34A853"],
    });
    setRsvpdEvents((prev) => [...prev, eventId]);
  };

  const filteredEvents = GDG_EVENTS.filter((e) => {
    const matchesStatus = statusFilter === "all" || e.status === statusFilter;
    const matchesCategory = categoryFilter === "all" || e.category === categoryFilter;
    const matchesSearch =
      e.title.toLowerCase().includes(search.toLowerCase()) ||
      e.description.toLowerCase().includes(search.toLowerCase()) ||
      e.track.toLowerCase().includes(search.toLowerCase());
    return matchesStatus && matchesCategory && matchesSearch;
  });

  const upcomingCount = GDG_EVENTS.filter((e) => e.status === "Upcoming").length;
  const completedCount = GDG_EVENTS.filter((e) => e.status === "Completed").length;

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-6 md:flex-row md:items-end">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-600 shadow-2xs">
              Official Chapter Calendar
            </span>
            <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-[10px] font-bold text-blue-800">
              {upcomingCount} Upcoming • {completedCount} Completed
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold text-zinc-900 md:text-3xl">
            Events, Workshops & <span className="google-gradient-text">Hackathons</span>
          </h1>
          <p className="mt-1 text-xs text-zinc-500 md:text-sm">
            Join hands-on build sessions, Google Cloud Study Jams, and competitive coding leagues.
          </p>
        </div>

        {/* Search and Filters */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-400" />
            <input
              type="text"
              placeholder="Search workshops, tracks..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-48 rounded-xl border border-zinc-200 bg-white pl-8 pr-3 py-1.5 text-xs text-zinc-800 focus:border-blue-500 focus:outline-none shadow-2xs"
            />
          </div>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 focus:border-blue-500 focus:outline-none shadow-2xs"
          >
            <option value="all">All Categories</option>
            <option value="Workshop">⚡ Workshops</option>
            <option value="Hackathon">🏆 Hackathons</option>
            <option value="Bootcamp">☁️ Bootcamps</option>
            <option value="Contest">🛡️ CTF & Contests</option>
          </select>
        </div>
      </div>

      {/* Status Toggle Pills */}
      <div className="flex items-center gap-2">
        <button
          onClick={() => setStatusFilter("all")}
          className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
            statusFilter === "all"
              ? "bg-zinc-900 text-white shadow-2xs"
              : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
          }`}
        >
          <Calendar className="h-3.5 w-3.5" />
          <span>All Events ({GDG_EVENTS.length})</span>
        </button>

        <button
          onClick={() => setStatusFilter("Upcoming")}
          className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
            statusFilter === "Upcoming"
              ? "bg-blue-600 text-white shadow-2xs"
              : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
          }`}
        >
          <span className="flex h-2 w-2 rounded-full bg-emerald-400" />
          <span>Upcoming ({upcomingCount})</span>
        </button>

        <button
          onClick={() => setStatusFilter("Completed")}
          className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
            statusFilter === "Completed"
              ? "bg-zinc-800 text-white shadow-2xs"
              : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
          }`}
        >
          <CalendarCheck className="h-3.5 w-3.5" />
          <span>Completed ({completedCount})</span>
        </button>
      </div>

      {/* Events Grid */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {filteredEvents.map((evt) => {
          const isRegistered = rsvpdEvents.includes(evt.id);
          const isCompleted = evt.status === "Completed";

          return (
            <div
              key={evt.id}
              className={`gdg-card group flex flex-col justify-between p-5 transition ${
                isCompleted ? "bg-zinc-50/70 border-zinc-200" : "hover:border-blue-300"
              }`}
            >
              <div>
                {/* Top badges & Date */}
                <div className="flex items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                        isCompleted
                          ? "bg-zinc-200 text-zinc-700"
                          : "bg-blue-100 text-blue-800"
                      }`}
                    >
                      {evt.category}
                    </span>
                    <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[10px] font-semibold text-zinc-700">
                      {evt.track}
                    </span>
                    {isCompleted ? (
                      <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800">
                        ✓ Completed
                      </span>
                    ) : (
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                        Registration Open
                      </span>
                    )}
                  </div>

                  {/* Date Badge */}
                  <div className="flex flex-col items-center justify-center rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-1 text-center shrink-0">
                    <span className="text-[10px] font-bold uppercase text-zinc-400">{evt.month}</span>
                    <span className="font-mono text-base font-extrabold text-zinc-900 leading-none">
                      {evt.day}
                    </span>
                  </div>
                </div>

                {/* Event Title & Description */}
                <h3 className="mt-3 text-base font-bold text-zinc-900 group-hover:text-blue-600 transition">
                  {evt.title}
                </h3>
                <p className="mt-1.5 text-xs text-zinc-500 leading-relaxed line-clamp-2">
                  {evt.description}
                </p>

                {/* Event Meta Details */}
                <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl bg-zinc-50/80 p-3 text-[11px] text-zinc-600">
                  <div className="flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-zinc-400" />
                    <span>{evt.time}</span>
                  </div>
                  <div className="flex items-center gap-1.5 truncate">
                    <MapPin className="h-3.5 w-3.5 text-zinc-400 shrink-0" />
                    <span className="truncate">{evt.location}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Users className="h-3.5 w-3.5 text-zinc-400" />
                    <span>
                      {evt.attendeesCount} / {evt.maxCapacity} {isCompleted ? "Attended" : "Registered"}
                    </span>
                  </div>
                  {evt.prizes && (
                    <div className="flex items-center gap-1.5 font-semibold text-emerald-700 truncate">
                      <Trophy className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                      <span className="truncate">{evt.prizes}</span>
                    </div>
                  )}
                </div>

                {/* Speakers / Leads */}
                {evt.speakers && (
                  <div className="mt-3 flex items-center gap-2">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                      Instructor:
                    </span>
                    <div className="flex -space-x-1.5">
                      {evt.speakers.map((s, idx) => (
                        <img
                          key={idx}
                          src={s.avatar}
                          alt={s.name}
                          title={`${s.name} (${s.role})`}
                          className="h-6 w-6 rounded-full object-cover ring-2 ring-white"
                        />
                      ))}
                    </div>
                    <span className="text-xs font-semibold text-zinc-700">
                      {evt.speakers.map((s) => `${s.name} (${s.role})`).join(", ")}
                    </span>
                  </div>
                )}
              </div>

              {/* Bottom Buttons */}
              <div className="mt-5 flex items-center justify-between border-t border-zinc-100 pt-3">
                  <button
                    onClick={() => {
                      if (onOpenChatWithPrompt) {
                        onOpenChatWithPrompt(`Tell me everything about ${evt.title} and what prerequisites I need to prepare.`);
                      }
                    }}
                    className="flex items-center gap-1.5 text-xs font-bold text-blue-600 hover:text-blue-700"
                  >
                    <BotLogo size="xs" />
                    <span>Ask &lt;DevNexus /&gt;</span>
                  </button>

                {isCompleted ? (
                  <div className="flex items-center gap-2">
                    {evt.recordingUrl && (
                      <button
                        onClick={() => {
                          if (onOpenChatWithPrompt) {
                            onOpenChatWithPrompt(`Give me a summary and recap of the ${evt.title} workshop.`);
                          }
                        }}
                        className="flex items-center gap-1 rounded-xl bg-zinc-100 px-3 py-1.5 text-xs font-bold text-zinc-700 hover:bg-zinc-200 transition"
                      >
                        <Video className="h-3.5 w-3.5 text-blue-600" />
                        <span>Watch Recap</span>
                      </button>
                    )}
                    {evt.resourcesUrl && (
                      <button
                        onClick={() => {
                          if (onOpenChatWithPrompt) {
                            onOpenChatWithPrompt(`What code labs and repository resources were used in ${evt.title}?`);
                          }
                        }}
                        className="flex items-center gap-1 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-bold text-zinc-700 hover:bg-zinc-50 transition"
                      >
                        <FileCode2 className="h-3.5 w-3.5 text-emerald-600" />
                        <span>Code Labs</span>
                      </button>
                    )}
                  </div>
                ) : isRegistered ? (
                  <div className="flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-700 border border-emerald-200">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>RSVP Confirmed</span>
                  </div>
                ) : (
                  <button
                    onClick={() => handleRsvp(evt.id)}
                    className="flex items-center gap-1.5 rounded-xl bg-zinc-950 px-4 py-1.5 text-xs font-bold text-white shadow hover:bg-zinc-800 transition active:scale-95"
                  >
                    <span>Register Now</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
