import React from "react";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { motion } from "motion/react";
import { NOTABLE_MOVERS } from "../../data/gdgData";
import type { NotableMover } from "../../data/gdgData";

interface NotableMoversProps {
  onSelectMover: (mover: NotableMover) => void;
}

export const NotableMovers: React.FC<NotableMoversProps> = ({ onSelectMover }) => {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-bold text-zinc-900 md:text-base">
            Notable Movers & Top Squads
          </h2>
          <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700">
            Sprint Leaderboard
          </span>
        </div>

        <div className="flex items-center gap-1">
          <button
            aria-label="Previous movers"
            className="rounded-lg border border-zinc-200 p-1 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-700"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            aria-label="Next movers"
            className="rounded-lg border border-zinc-200 p-1 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-700"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Grid of 4 mover cards with motion hover */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {NOTABLE_MOVERS.map((item, idx) => {
          const isPositive = item.momentum > 0;
          return (
            <motion.div
              key={item.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: idx * 0.05 }}
              whileHover={{ y: -3, transition: { duration: 0.15 } }}
              onClick={() => onSelectMover(item)}
              className="gdg-card group relative flex flex-col justify-between p-4 cursor-pointer hover:border-blue-300"
            >
              {/* Header of card: Code + Track + Avatar */}
              <div>
                <div className="flex items-start justify-between">
                  <div>
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-sm font-black tracking-tight text-zinc-900">
                        {item.code}
                      </span>
                      <span className="text-[10px] font-bold text-zinc-400">•</span>
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-blue-600">
                        Rank #{item.rank}
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-zinc-800 line-clamp-1 mt-0.5">
                      {item.name}
                    </p>
                    <p className="text-[11px] text-zinc-500 line-clamp-1">
                      {item.track}
                    </p>
                  </div>

                  <img
                    src={item.avatar}
                    alt={item.name}
                    className="h-9 w-9 rounded-xl object-cover ring-1 ring-zinc-200 shadow-2xs group-hover:scale-105 transition-transform"
                  />
                </div>

                {/* Score & Risk Level row */}
                <div className="mt-4 grid grid-cols-2 gap-2 border-t border-zinc-100 pt-3">
                  <div>
                    <span className="text-[10px] text-zinc-400 font-medium">
                      {item.valuationLabel}
                    </span>
                    <p className="font-mono text-xs font-bold text-zinc-800">
                      {item.valuationValue}
                    </p>
                  </div>
                  <div>
                    <span className="text-[10px] text-zinc-400 font-medium">
                      Risk level
                    </span>
                    <div className="flex items-center gap-1">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          item.riskLevel === "Low"
                            ? "bg-emerald-500"
                            : item.riskLevel === "Medium"
                            ? "bg-amber-500"
                            : "bg-red-500"
                        }`}
                      />
                      <span className="text-xs font-medium text-zinc-700">
                        {item.riskLevel}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Bottom row: Points + Momentum + Plus button */}
              <div className="mt-4 flex items-center justify-between border-t border-zinc-100 pt-3">
                <div>
                  <div className="font-mono text-sm font-extrabold text-zinc-900">
                    {item.points.toLocaleString()} pts
                  </div>
                  <div className="flex items-center gap-1 text-[11px] font-bold">
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        isPositive ? "bg-emerald-500" : "bg-red-500"
                      }`}
                    />
                    <span
                      className={isPositive ? "text-emerald-600" : "text-red-500"}
                    >
                      {isPositive ? `+${item.momentum}%` : `${item.momentum}%`}
                    </span>
                  </div>
                </div>

                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectMover(item);
                  }}
                  className="flex h-7 w-7 items-center justify-center rounded-full border border-zinc-200 text-zinc-600 transition hover:bg-zinc-900 hover:text-white hover:border-zinc-900"
                  title="View Team Details"
                >
                  <Plus className="h-4 w-4" />
                </button>
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
};
