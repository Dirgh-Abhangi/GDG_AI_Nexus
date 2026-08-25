import React, { useState } from "react";
import { Search, Plus } from "lucide-react";
import { LEADERBOARD_LISTINGS } from "../../data/gdgData";
import type { LeaderboardListing } from "../../data/gdgData";

interface LeaderboardTableProps {
  onSelectItem: (item: LeaderboardListing) => void;
}

export const LeaderboardTable: React.FC<LeaderboardTableProps> = ({
  onSelectItem,
}) => {
  const [activeTab, setActiveTab] = useState<"all" | "hackathon" | "cp" | "project">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [trackFilter, setTrackFilter] = useState("all");

  const filteredItems = LEADERBOARD_LISTINGS.filter((item) => {
    const matchesTab = activeTab === "all" || item.type === activeTab;
    const matchesTrack = trackFilter === "all" || item.track.toLowerCase().includes(trackFilter.toLowerCase());
    const matchesSearch =
      item.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.track.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (item.projectName && item.projectName.toLowerCase().includes(searchQuery.toLowerCase()));

    return matchesTab && matchesTrack && matchesSearch;
  });

  return (
    <div className="gdg-card overflow-hidden">
      {/* Header controls matching screenshot */}
      <div className="flex flex-col gap-3 border-b border-zinc-100 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-bold text-zinc-900 md:text-base">Listings & Leaderboard</h2>
          <div className="flex items-center gap-1 rounded-xl bg-zinc-100/80 p-1">
            <button
              onClick={() => setActiveTab("all")}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                activeTab === "all"
                  ? "bg-white text-zinc-900 shadow-2xs"
                  : "text-zinc-500 hover:text-zinc-800"
              }`}
            >
              All
            </button>
            <button
              onClick={() => setActiveTab("hackathon")}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                activeTab === "hackathon"
                  ? "bg-white text-zinc-900 shadow-2xs"
                  : "text-zinc-500 hover:text-zinc-800"
              }`}
            >
              Hackathon Teams
            </button>
            <button
              onClick={() => setActiveTab("cp")}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                activeTab === "cp"
                  ? "bg-white text-zinc-900 shadow-2xs"
                  : "text-zinc-500 hover:text-zinc-800"
              }`}
            >
              CP Contestants
            </button>
            <button
              onClick={() => setActiveTab("project")}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                activeTab === "project"
                  ? "bg-white text-zinc-900 shadow-2xs"
                  : "text-zinc-500 hover:text-zinc-800"
              }`}
            >
              Projects
            </button>
          </div>
        </div>

        {/* Search & Filter pills */}
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-zinc-400" />
            <input
              type="text"
              placeholder="Search listings..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-36 rounded-xl border border-zinc-200 bg-zinc-50/70 pl-8 pr-3 py-1.5 text-xs text-zinc-800 placeholder-zinc-400 focus:border-blue-400 focus:bg-white focus:outline-none sm:w-48"
            />
          </div>

          <select
            value={trackFilter}
            onChange={(e) => setTrackFilter(e.target.value)}
            className="rounded-xl border border-zinc-200 bg-zinc-50/70 px-2.5 py-1.5 text-xs font-medium text-zinc-700 focus:border-blue-400 focus:outline-none"
          >
            <option value="all">All Tracks</option>
            <option value="AI">AI & Machine Learning</option>
            <option value="Web">Web & Frontend</option>
            <option value="Cloud">Cloud & DevOps</option>
            <option value="Mobile">Mobile & Flutter</option>
            <option value="Competitive">Competitive Programming</option>
          </select>
        </div>
      </div>

      {/* Table Listings */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-zinc-100 bg-zinc-50/50 text-[11px] font-bold uppercase tracking-wider text-zinc-400">
            <tr>
              <th className="py-3 pl-4 pr-2 font-medium">Rank & Name</th>
              <th className="px-3 py-3 font-medium">Track / Domain</th>
              <th className="px-3 py-3 font-medium">Key Project / Handle</th>
              <th className="px-3 py-3 font-medium text-right">Score</th>
              <th className="px-3 py-3 font-medium text-right">Valuation / Prize</th>
              <th className="px-3 py-3 font-medium text-right">Momentum</th>
              <th className="px-3 py-3 font-medium text-center">Status</th>
              <th className="py-3 pl-2 pr-4 text-right font-medium">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100">
            {filteredItems.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-8 text-center text-zinc-500">
                  No matching teams or contestants found.
                </td>
              </tr>
            ) : (
              filteredItems.map((item) => {
                return (
                  <tr
                    key={item.id}
                    onClick={() => onSelectItem(item)}
                    className="group cursor-pointer transition hover:bg-zinc-50/80"
                  >
                    {/* Rank & Name */}
                    <td className="py-3.5 pl-4 pr-2">
                      <div className="flex items-center gap-3">
                        <span className="font-mono text-xs font-bold text-zinc-400 w-4 text-center">
                          #{item.rank}
                        </span>
                        <img
                          src={item.avatar}
                          alt={item.name}
                          className="h-8 w-8 rounded-full object-cover ring-1 ring-zinc-200"
                        />
                        <div>
                          <p className="font-bold text-zinc-900 group-hover:text-blue-600 transition">
                            {item.name}
                          </p>
                          <span className="text-[10px] text-zinc-400">
                            {item.handle || item.type.toUpperCase()}
                          </span>
                        </div>
                      </div>
                    </td>

                    {/* Track */}
                    <td className="px-3 py-3.5 text-zinc-600 font-medium">
                      {item.track}
                    </td>

                    {/* Project */}
                    <td className="px-3 py-3.5">
                      <div className="flex items-center gap-1.5 text-zinc-700">
                        <span className="truncate max-w-[160px] font-medium">
                          {item.projectName || "General Submission"}
                        </span>
                      </div>
                    </td>

                    {/* Score */}
                    <td className="px-3 py-3.5 text-right font-mono font-bold text-zinc-800">
                      {item.score.toLocaleString()}
                    </td>

                    {/* Prize / Rating */}
                    <td className="px-3 py-3.5 text-right font-semibold text-zinc-700">
                      {item.prizeOrRating}
                    </td>

                    {/* Momentum */}
                    <td className="px-3 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1 font-bold text-[11px]">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            item.isPositive ? "bg-emerald-500" : "bg-red-500"
                          }`}
                        />
                        <span
                          className={
                            item.isPositive ? "text-emerald-600" : "text-red-500"
                          }
                        >
                          {item.isPositive ? `+${item.change}%` : `${item.change}%`}
                        </span>
                      </div>
                    </td>

                    {/* Status Badge */}
                    <td className="px-3 py-3.5 text-center">
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                          item.statusBadge === "Top 1%" || item.statusBadge === "Grandmaster"
                            ? "bg-purple-100 text-purple-700"
                            : item.statusBadge === "Finalist" || item.statusBadge === "Candidate Master"
                            ? "bg-blue-100 text-blue-700"
                            : "bg-zinc-100 text-zinc-700"
                        }`}
                      >
                        {item.statusBadge}
                      </span>
                    </td>

                    {/* Action (+) */}
                    <td className="py-3.5 pl-2 pr-4 text-right">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectItem(item);
                        }}
                        className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-zinc-200 text-zinc-500 transition hover:border-zinc-900 hover:bg-zinc-900 hover:text-white"
                        title="View details"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
