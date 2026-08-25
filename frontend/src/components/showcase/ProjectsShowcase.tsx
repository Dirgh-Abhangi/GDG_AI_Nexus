import React, { useState } from "react";
import { Code2, Star, GitFork, Search } from "lucide-react";
import { OPEN_SOURCE_PROJECTS } from "../../data/gdgData";
import { BotLogo } from "../common/BotLogo";

interface ProjectsShowcaseProps {
  onOpenChatWithPrompt?: (prompt: string) => void;
}

export const ProjectsShowcase: React.FC<ProjectsShowcaseProps> = ({ onOpenChatWithPrompt }) => {
  const [trackFilter, setTrackFilter] = useState("all");
  const [search, setSearch] = useState("");

  const totalStars = OPEN_SOURCE_PROJECTS.reduce((acc, p) => acc + p.stars, 0);
  const totalForks = OPEN_SOURCE_PROJECTS.reduce((acc, p) => acc + p.forks, 0);

  const filteredProjects = OPEN_SOURCE_PROJECTS.filter((p) => {
    const matchesTrack = trackFilter === "all" || p.track.toLowerCase().includes(trackFilter.toLowerCase());
    const matchesSearch =
      p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.description.toLowerCase().includes(search.toLowerCase()) ||
      p.lead.toLowerCase().includes(search.toLowerCase());
    return matchesTrack && matchesSearch;
  });

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-6 md:flex-row md:items-end">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-600 shadow-2xs">
              Open-Source Engineering
            </span>
            <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
              ⭐ {totalStars}+ Total GitHub Stars
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold text-zinc-900 md:text-3xl">
            Chapter <span className="google-gradient-text">Open-Source Projects</span> ({OPEN_SOURCE_PROJECTS.length})
          </h1>
          <p className="mt-1 text-xs text-zinc-500 md:text-sm">
            12 production-ready open source student projects built, tested, and maintained by GDG On Campus.
          </p>
        </div>

        {/* Search & Filters */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-400" />
            <input
              type="text"
              placeholder="Search projects..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-48 rounded-xl border border-zinc-200 bg-white pl-8 pr-3 py-1.5 text-xs text-zinc-800 focus:border-blue-500 focus:outline-none shadow-2xs"
            />
          </div>

          <select
            value={trackFilter}
            onChange={(e) => setTrackFilter(e.target.value)}
            className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 focus:border-blue-500 focus:outline-none shadow-2xs"
          >
            <option value="all">All Tracks</option>
            <option value="AI">AI & Machine Learning</option>
            <option value="Web">Web & Frontend</option>
            <option value="App">Mobile & Flutter</option>
            <option value="Cloud">Cloud & DevOps</option>
            <option value="Cyber">Cybersecurity</option>
            <option value="Design">Design & Media</option>
          </select>
        </div>
      </div>

      {/* Metrics Banner */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-center shadow-2xs">
          <span className="font-mono text-xl font-black text-zinc-900">12</span>
          <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Active Repositories</p>
        </div>
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-center shadow-2xs">
          <span className="font-mono text-xl font-black text-amber-500">{totalStars}+</span>
          <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">GitHub Stars</p>
        </div>
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-center shadow-2xs">
          <span className="font-mono text-xl font-black text-blue-600">{totalForks}+</span>
          <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Forks & Contributions</p>
        </div>
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-center shadow-2xs">
          <span className="font-mono text-xl font-black text-emerald-600">100%</span>
          <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Open-Source Apache 2.0</p>
        </div>
      </div>

      {/* Projects Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {filteredProjects.map((proj) => (
          <div
            key={proj.id}
            className="gdg-card group flex flex-col justify-between p-5 hover:border-blue-300 transition"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-[10px] font-bold text-blue-800">
                  {proj.track}
                </span>
                <span
                  className={`rounded-md px-2 py-0.5 text-[9px] font-bold ${
                    proj.status === "Production"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-zinc-100 text-zinc-700"
                  }`}
                >
                  {proj.status}
                </span>
              </div>

              <h3 className="mt-3 text-sm font-bold text-zinc-900 group-hover:text-blue-600 transition">
                {proj.name}
              </h3>
              <p className="mt-1.5 text-xs text-zinc-500 leading-relaxed line-clamp-3">
                {proj.description}
              </p>

              {/* Tech Stack */}
              <div className="mt-3 flex flex-wrap gap-1">
                {proj.techStack.map((t, idx) => (
                  <span
                    key={idx}
                    className="rounded bg-zinc-100 px-1.5 py-0.5 text-[9px] font-medium text-zinc-600"
                  >
                    {t}
                  </span>
                ))}
              </div>
            </div>

            {/* Stars, Lead & Action */}
            <div className="mt-4 border-t border-zinc-100 pt-3 flex items-center justify-between">
              <div className="flex items-center gap-3 text-xs text-zinc-600">
                <div className="flex items-center gap-1 font-mono font-bold text-amber-600">
                  <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
                  <span>{proj.stars}</span>
                </div>
                <div className="flex items-center gap-1 font-mono text-zinc-500">
                  <GitFork className="h-3.5 w-3.5" />
                  <span>{proj.forks}</span>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    if (onOpenChatWithPrompt) {
                      onOpenChatWithPrompt(`Explain how ${proj.name} works and how I can contribute to its codebase.`);
                    }
                  }}
                  className="flex items-center gap-1 text-[11px] font-bold text-blue-600 hover:text-blue-700"
                >
                  <BotLogo size="xs" />
                  <span>&lt;DevNexus /&gt;</span>
                </button>

                <a
                  href={proj.repoUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 rounded-lg bg-zinc-900 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-zinc-800"
                >
                  <Code2 className="h-3 w-3" />
                  <span>Code</span>
                </a>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
