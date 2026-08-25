import React, { useState } from "react";
import { Mail, Globe, Code } from "lucide-react";
import { TEAM_MEMBERS } from "../../data/gdgData";
import { BotLogo } from "../common/BotLogo";

interface TeamDirectoryProps {
  onAskAboutMember?: (name: string) => void;
}

export const TeamDirectory: React.FC<TeamDirectoryProps> = ({ onAskAboutMember }) => {
  const [domainFilter, setDomainFilter] = useState("all");

  const domains = [
    { id: "all", label: "All Members" },
    { id: "Core Leadership", label: "Core Leadership" },
    { id: "AIML", label: "AIML" },
    { id: "Web Dev", label: "Web Dev" },
    { id: "App Dev", label: "App Dev" },
    { id: "Cloud", label: "Cloud" },
    { id: "Cybersecurity", label: "Cybersecurity" },
    { id: "Design", label: "Design" },
  ];

  const filteredMembers = TEAM_MEMBERS.filter(
    (m) => domainFilter === "all" || m.domain === domainFilter
  );

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-6 md:flex-row md:items-end">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-600 shadow-2xs">
              Community Leadership
            </span>
            <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800">
              150+ Member Community
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold text-zinc-900 md:text-3xl">
            Meet the <span className="google-gradient-text">GDG On Campus</span> Core Team & Leads
          </h1>
          <p className="mt-1 text-xs text-zinc-500 md:text-sm">
            Student leads, executive mentors, and domain architects driving tech excellence in 2025–26.
          </p>
        </div>

        {/* Filter pills */}
        <div className="flex flex-wrap gap-1.5">
          {domains.map((d) => (
            <button
              key={d.id}
              onClick={() => setDomainFilter(d.id)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                domainFilter === d.id
                  ? "bg-zinc-900 text-white shadow-2xs"
                  : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
              }`}
            >
              {d.label}
            </button>
          ))}
        </div>
      </div>

      {/* Grid of Team Members */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {filteredMembers.map((member) => (
          <div
            key={member.id}
            className="gdg-card group flex flex-col justify-between p-5 hover:border-blue-300 transition"
          >
            <div>
              {/* Avatar + Domain badge */}
              <div className="flex items-start justify-between">
                <img
                  src={member.avatar}
                  alt={member.name}
                  className="h-16 w-16 rounded-2xl object-cover ring-2 ring-zinc-100 shadow-2xs group-hover:scale-105 transition-transform"
                />
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                    member.domain === "Core Leadership"
                      ? "bg-purple-100 text-purple-800"
                      : member.domain === "AIML"
                      ? "bg-blue-100 text-blue-800"
                      : member.domain === "Web Dev"
                      ? "bg-amber-100 text-amber-800"
                      : member.domain === "Cloud"
                      ? "bg-emerald-100 text-emerald-800"
                      : member.domain === "Cybersecurity"
                      ? "bg-red-100 text-red-800"
                      : "bg-zinc-100 text-zinc-700"
                  }`}
                >
                  {member.domain}
                </span>
              </div>

              {/* Name & Role */}
              <div className="mt-4">
                <h3 className="text-base font-bold text-zinc-900 group-hover:text-blue-600 transition">
                  {member.name}
                </h3>
                <p className="text-xs font-bold text-blue-700">{member.role}</p>
                <p className="mt-2 text-xs text-zinc-500 leading-relaxed line-clamp-3">
                  {member.bio}
                </p>
              </div>

              {/* Badges */}
              <div className="mt-3 flex flex-wrap gap-1">
                {member.badges.map((b, i) => (
                  <span
                    key={i}
                    className="rounded-md bg-zinc-100 px-1.5 py-0.5 text-[9px] font-medium text-zinc-600"
                  >
                    {b}
                  </span>
                ))}
              </div>
            </div>

            {/* Social Links & Action */}
            <div className="mt-4 flex items-center justify-between border-t border-zinc-100 pt-3">
              <div className="flex items-center gap-1 text-zinc-400">
                {member.github && (
                  <a
                    href={member.github}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-lg p-1.5 hover:bg-zinc-100 hover:text-zinc-800 transition"
                    title="GitHub"
                  >
                    <Code className="h-3.5 w-3.5" />
                  </a>
                )}
                {member.linkedin && (
                  <a
                    href={member.linkedin}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-lg p-1.5 hover:bg-zinc-100 hover:text-blue-600 transition"
                    title="LinkedIn"
                  >
                    <Globe className="h-3.5 w-3.5" />
                  </a>
                )}
                <a
                  href={`mailto:${member.email}`}
                  className="rounded-lg p-1.5 hover:bg-zinc-100 hover:text-zinc-800 transition"
                  title={member.email}
                >
                  <Mail className="h-3.5 w-3.5" />
                </a>
              </div>

              {onAskAboutMember && (
                <button
                  onClick={() => onAskAboutMember(member.name)}
                  className="flex items-center gap-1.5 rounded-lg bg-blue-50 px-2.5 py-1 text-[11px] font-bold text-blue-700 hover:bg-blue-100 transition"
                  title="Ask <DevNexus /> about collaborating"
                >
                  <BotLogo size="xs" />
                  <span>Connect</span>
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
