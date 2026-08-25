import React from "react";
import { Newspaper } from "lucide-react";
import { GDG_ACHIEVEMENTS } from "../../data/gdgData";
import type { GDGAchievement } from "../../data/gdgData";

interface AchievementsWidgetProps {
  onSelectAchievement: (achievement: GDGAchievement) => void;
}

export const AchievementsWidget: React.FC<AchievementsWidgetProps> = ({
  onSelectAchievement,
}) => {
  return (
    <div className="gdg-card p-4 space-y-3.5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
          <Newspaper className="h-3.5 w-3.5 text-red-500" />
          <span>Latest News & GDG Achievements</span>
        </div>
      </div>

      {/* List of News cards matching Screenshot 1 */}
      <div className="space-y-3">
        {GDG_ACHIEVEMENTS.map((item) => {
          return (
            <div
              key={item.id}
              onClick={() => onSelectAchievement(item)}
              className="group flex gap-3 rounded-xl border border-zinc-100 p-2.5 transition hover:border-blue-200 hover:bg-zinc-50/60 cursor-pointer"
            >
              {/* Thumbnail image matching BBC / Sky Sports thumbnail style */}
              <img
                src={item.image}
                alt={item.title}
                className="h-16 w-16 rounded-xl object-cover ring-1 ring-zinc-200 shrink-0 group-hover:scale-105 transition-transform"
              />

              {/* News details */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-1.5 text-[10px] text-zinc-400">
                  <span className="flex h-1.5 w-1.5 rounded-full bg-blue-500" />
                  <span className="font-bold text-zinc-700 truncate">{item.source}</span>
                  <span>•</span>
                  <span>{item.timeAgo}</span>
                </div>

                <h3 className="mt-1 text-xs font-bold text-zinc-900 group-hover:text-blue-600 transition line-clamp-2 leading-snug">
                  {item.title}
                </h3>

                <div className="mt-2 flex items-center gap-1.5">
                  <span className="rounded-md bg-zinc-100 px-1.5 py-0.5 text-[9px] font-semibold text-zinc-600">
                    {item.tag}
                  </span>
                  <span
                    className={`rounded-md px-1.5 py-0.5 text-[9px] font-semibold ${
                      item.impactLevel === "High Impact"
                        ? "bg-red-50 text-red-700"
                        : "bg-emerald-50 text-emerald-700"
                    }`}
                  >
                    {item.impactLevel}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
