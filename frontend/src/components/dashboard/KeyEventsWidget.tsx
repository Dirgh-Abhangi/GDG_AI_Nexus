import React from "react";
import { Calendar, ArrowRight } from "lucide-react";
import { GDG_EVENTS } from "../../data/gdgData";
import type { GDGEvent } from "../../data/gdgData";

interface KeyEventsWidgetProps {
  onSelectEvent: (event: GDGEvent) => void;
  onQuickRsvp: (event: GDGEvent) => void;
}

export const KeyEventsWidget: React.FC<KeyEventsWidgetProps> = ({
  onSelectEvent,
  onQuickRsvp,
}) => {
  return (
    <div className="gdg-card p-4 space-y-3.5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
            <Calendar className="h-3.5 w-3.5 text-blue-500" />
            <span>Key Dates & Events</span>
          </div>
          <p className="text-xs font-semibold text-zinc-800 mt-0.5">
            Know when impactful hackathons & workshops happen
          </p>
        </div>
      </div>

      {/* List of event cards matching Screenshot 1 right panel */}
      <div className="space-y-3">
        {GDG_EVENTS.slice(0, 3).map((event) => {
          return (
            <div
              key={event.id}
              onClick={() => onSelectEvent(event)}
              className="group flex items-start gap-3 rounded-xl border border-zinc-100 p-2.5 transition hover:border-blue-200 hover:bg-blue-50/30 cursor-pointer"
            >
              {/* Day / Month Box like Mon 18 / Mon 03 in screenshot */}
              <div className="flex flex-col items-center justify-center rounded-xl border border-zinc-200 bg-zinc-50 px-2.5 py-2 text-center shrink-0 w-14 group-hover:border-blue-300 group-hover:bg-blue-50 transition">
                <span className="text-[10px] font-bold uppercase text-zinc-400">
                  {event.month}
                </span>
                <span className="font-mono text-base font-extrabold text-zinc-900 leading-tight">
                  {event.day}
                </span>
              </div>

              {/* Event Content */}
              <div className="flex-1 min-w-0">
                <h3 className="text-xs font-bold text-zinc-900 group-hover:text-blue-600 transition truncate">
                  {event.title}
                </h3>
                <p className="text-[11px] text-zinc-500 line-clamp-2 mt-0.5 leading-snug">
                  {event.description}
                </p>

                <div className="mt-2 flex items-center justify-between">
                  <span className="text-[10px] font-medium text-zinc-400">
                    {event.date.split(",")[0]} • 2026
                  </span>

                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onQuickRsvp(event);
                    }}
                    className="inline-flex items-center gap-1 rounded-full bg-zinc-950 px-2 py-0.5 text-[10px] font-bold text-white transition hover:bg-blue-600"
                  >
                    <span>RSVP</span>
                    <ArrowRight className="h-2.5 w-2.5" />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
