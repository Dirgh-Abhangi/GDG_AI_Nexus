import React, { useState } from "react";
import {
  Award,
  Users,
  Calendar,
  CheckCircle2,
  Mail,
  ArrowRight,
  ShieldCheck,
  Code2,
  RefreshCw,
  Handshake
} from "lucide-react";
import { CLUB_KNOWLEDGE_BASE } from "../../data/gdgData";
import { GDGLogo } from "../common/GDGLogo";
import { BotLogo } from "../common/BotLogo";

interface AboutChapterProps {
  onOpenChatWithPrompt?: (prompt: string) => void;
}

export const AboutChapter: React.FC<AboutChapterProps> = ({ onOpenChatWithPrompt }) => {
  const [activeSubTab, setActiveSubTab] = useState<"overview" | "recruitment" | "rules" | "leadership" | "achievements">("overview");

  const { leadership, recruitment, rules, achievements, partnerClubs } = CLUB_KNOWLEDGE_BASE;

  return (
    <div className="space-y-8 pb-16">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-3xl border border-zinc-200 bg-gradient-to-br from-white via-zinc-50 to-blue-50/50 p-6 md:p-10 shadow-2xs">
        <div className="relative z-10 flex flex-col gap-6 md:flex-row md:items-center md:justify-between">
          <div className="max-w-2xl space-y-3">
            <GDGLogo size="lg" />
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <span className="rounded-full bg-blue-100 px-3 py-0.5 text-xs font-bold text-blue-800">
                Founded in {CLUB_KNOWLEDGE_BASE.foundedYear}
              </span>
              <span className="rounded-full bg-emerald-100 px-3 py-0.5 text-xs font-bold text-emerald-800">
                {CLUB_KNOWLEDGE_BASE.membersCount}
              </span>
              <span className="rounded-full bg-amber-100 px-3 py-0.5 text-xs font-bold text-amber-800">
                🏆 DevFest 2024 Winner
              </span>
            </div>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900 md:text-4xl leading-tight">
              Empowering student developers to build with{" "}
              <span className="google-gradient-text">Google technologies</span>
            </h1>
            <p className="text-xs text-zinc-600 md:text-sm leading-relaxed">
              {CLUB_KNOWLEDGE_BASE.description} We organize hands-on technical workshops, campus hackathons, open-source sprints, and industry mentorship sessions.
            </p>
          </div>

          <div className="flex flex-col gap-2 shrink-0">
            <button
              onClick={() => {
                if (onOpenChatWithPrompt) {
                  onOpenChatWithPrompt("I want to apply for GDG On Campus recruitment! What are the steps and application form?");
                }
              }}
              className="obsidian-shine-btn flex items-center justify-center gap-2 rounded-2xl bg-zinc-950 px-6 py-3.5 text-xs font-bold text-white shadow-md hover:border-blue-500/80 hover:scale-102 active:scale-98 transition"
            >
              <BotLogo size="xs" variant="glow" />
              <span>Apply with &lt;DevNexus /&gt;</span>
            </button>
            <span className="text-center text-[11px] text-zinc-400 font-medium">
              Window: {recruitment.window} • 1st to 3rd Year
            </span>
          </div>
        </div>

        {/* Stats Grid */}
        <div className="mt-8 grid grid-cols-2 gap-3 border-t border-zinc-200/80 pt-6 sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded-2xl bg-white p-3.5 text-center border border-zinc-200/60 shadow-2xs">
            <span className="font-mono text-xl font-black text-zinc-900 md:text-2xl">
              150+
            </span>
            <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Tech Enthusiasts</p>
          </div>
          <div className="rounded-2xl bg-white p-3.5 text-center border border-zinc-200/60 shadow-2xs">
            <span className="font-mono text-xl font-black text-blue-600 md:text-2xl">
              2022
            </span>
            <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Founded Year</p>
          </div>
          <div className="rounded-2xl bg-white p-3.5 text-center border border-zinc-200/60 shadow-2xs">
            <span className="font-mono text-xl font-black text-amber-500 md:text-2xl">
              25+
            </span>
            <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Workshops '24-25</p>
          </div>
          <div className="rounded-2xl bg-white p-3.5 text-center border border-zinc-200/60 shadow-2xs">
            <span className="font-mono text-xl font-black text-emerald-600 md:text-2xl">
              12
            </span>
            <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">OSS Projects</p>
          </div>
          <div className="rounded-2xl bg-white p-3.5 text-center border border-zinc-200/60 shadow-2xs">
            <span className="font-mono text-xl font-black text-purple-600 md:text-2xl">
              500+
            </span>
            <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">GitHub Stars</p>
          </div>
          <div className="rounded-2xl bg-white p-3.5 text-center border border-zinc-200/60 shadow-2xs">
            <span className="font-mono text-xl font-black text-red-500 md:text-2xl">
              3
            </span>
            <p className="text-[10px] font-bold text-zinc-400 uppercase mt-0.5">Club Partners</p>
          </div>
        </div>
      </div>

      {/* Navigation Sub-Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-zinc-200/80 pb-3">
        {[
          { id: "overview", label: "Overview & Mission", icon: Users },
          { id: "recruitment", label: "Recruitment Pipeline (Sept 1–15)", icon: Calendar },
          { id: "rules", label: "Club Rules & Guidelines", icon: ShieldCheck },
          { id: "leadership", label: "Executive Contacts", icon: Mail },
          { id: "achievements", label: "Achievements & DevFest '24", icon: Award },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeSubTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveSubTab(tab.id as any)}
              className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                isActive
                  ? "bg-zinc-900 text-white shadow-2xs"
                  : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
              }`}
            >
              <Icon className={`h-3.5 w-3.5 ${isActive ? "text-blue-400" : "text-zinc-400"}`} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* SUB-VIEW 1: RECRUITMENT PIPELINE */}
      {(activeSubTab === "recruitment" || activeSubTab === "overview") && (
        <div className="space-y-4">
          <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-zinc-900 md:text-xl">
                  Official Recruitment Process & Roadmap
                </h2>
                <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-[10px] font-bold text-blue-800">
                  Window: {recruitment.window}
                </span>
              </div>
              <p className="text-xs text-zinc-500 mt-0.5">
                Eligibility: {recruitment.eligibility}
              </p>
            </div>

            <button
              onClick={() => {
                if (onOpenChatWithPrompt) {
                  onOpenChatWithPrompt("I want to fill the GDG candidate application form. Can you guide me?");
                }
              }}
              className="flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white shadow hover:bg-blue-700 transition"
            >
              <BotLogo size="xs" />
              <span>Launch &lt;DevNexus /&gt; Application Form</span>
            </button>
          </div>

          {/* 5-Step Pipeline Card */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
            {recruitment.pipeline.map((step, idx) => (
              <div
                key={step.step}
                className="gdg-card relative flex flex-col justify-between p-4 bg-white hover:border-blue-300 transition"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="flex h-7 w-7 items-center justify-center rounded-full bg-blue-50 font-mono text-xs font-black text-blue-700">
                      0{step.step}
                    </span>
                    <span className="rounded-md bg-zinc-100 px-1.5 py-0.5 text-[9px] font-semibold text-zinc-600">
                      {step.duration}
                    </span>
                  </div>

                  <h3 className="mt-3 text-xs font-bold text-zinc-900">
                    {step.title}
                  </h3>
                  <p className="mt-1 text-[11px] text-zinc-500 leading-relaxed">
                    {step.description}
                  </p>
                </div>

                <div className="mt-3 pt-2 border-t border-zinc-100 flex items-center justify-between text-[10px] font-semibold text-blue-600">
                  <span>Phase {step.step}</span>
                  {idx < recruitment.pipeline.length - 1 ? (
                    <ArrowRight className="h-3 w-3 text-zinc-300" />
                  ) : (
                    <CheckCircle2 className="h-3 w-3 text-emerald-500" />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* SUB-VIEW 2: CLUB RULES & GUIDELINES */}
      {(activeSubTab === "rules" || activeSubTab === "overview") && (
        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-bold text-zinc-900 md:text-xl">
              Club Rules & Membership Guidelines
            </h2>
            <p className="text-xs text-zinc-500">
              Clear accountability guidelines to ensure active participation and project delivery.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {rules.map((rule) => {
              const iconMap = {
                activity: Calendar,
                alumni: Users,
                switch: RefreshCw,
                project: Code2
              };
              const Icon = iconMap[rule.iconType] || ShieldCheck;
              return (
                <div key={rule.id} className="gdg-card p-5 space-y-3 hover:border-zinc-300 transition">
                  <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-zinc-100 text-zinc-800">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-zinc-900">{rule.title}</h3>
                    <p className="text-xs font-semibold text-blue-600 mt-0.5">{rule.summary}</p>
                  </div>
                  <p className="text-xs text-zinc-500 leading-relaxed border-t border-zinc-100 pt-2">
                    {rule.details}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* SUB-VIEW 3: LEADERSHIP & CONTACTS */}
      {(activeSubTab === "leadership" || activeSubTab === "overview") && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold text-zinc-900 md:text-xl">
                Core Executive Contacts & Mentors
              </h2>
              <p className="text-xs text-zinc-500">
                Reach out directly for sponsorships, project collaboration, or guidance.
              </p>
            </div>
            <a
              href={`mailto:${leadership.generalEmail}`}
              className="hidden sm:flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-bold text-zinc-700 hover:bg-zinc-50"
            >
              <Mail className="h-3.5 w-3.5 text-zinc-500" />
              <span>{leadership.generalEmail}</span>
            </a>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {/* President */}
            <div className="gdg-card p-5 space-y-3">
              <div className="flex items-center gap-3">
                <img
                  src={leadership.president.avatar}
                  alt={leadership.president.name}
                  className="h-12 w-12 rounded-2xl object-cover ring-2 ring-blue-100"
                />
                <div>
                  <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-800">
                    Executive Lead
                  </span>
                  <h3 className="text-sm font-bold text-zinc-900 mt-1">{leadership.president.name}</h3>
                  <p className="text-xs font-semibold text-blue-700">{leadership.president.role}</p>
                </div>
              </div>
              <p className="text-xs text-zinc-500 leading-relaxed">{leadership.president.bio}</p>
              <a
                href={`mailto:${leadership.president.email}`}
                className="flex items-center gap-1.5 text-xs font-bold text-blue-600 hover:text-blue-800 border-t border-zinc-100 pt-2"
              >
                <Mail className="h-3.5 w-3.5" />
                <span>{leadership.president.email}</span>
              </a>
            </div>

            {/* Vice President */}
            <div className="gdg-card p-5 space-y-3">
              <div className="flex items-center gap-3">
                <img
                  src={leadership.vp.avatar}
                  alt={leadership.vp.name}
                  className="h-12 w-12 rounded-2xl object-cover ring-2 ring-emerald-100"
                />
                <div>
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                    Operations
                  </span>
                  <h3 className="text-sm font-bold text-zinc-900 mt-1">{leadership.vp.name}</h3>
                  <p className="text-xs font-semibold text-emerald-700">{leadership.vp.role}</p>
                </div>
              </div>
              <p className="text-xs text-zinc-500 leading-relaxed">{leadership.vp.bio}</p>
              <a
                href={`mailto:${leadership.vp.email}`}
                className="flex items-center gap-1.5 text-xs font-bold text-emerald-700 hover:text-emerald-900 border-t border-zinc-100 pt-2"
              >
                <Mail className="h-3.5 w-3.5" />
                <span>{leadership.vp.email}</span>
              </a>
            </div>

            {/* Tech Head */}
            <div className="gdg-card p-5 space-y-3">
              <div className="flex items-center gap-3">
                <img
                  src={leadership.techHead.avatar}
                  alt={leadership.techHead.name}
                  className="h-12 w-12 rounded-2xl object-cover ring-2 ring-purple-100"
                />
                <div>
                  <span className="rounded-full bg-purple-100 px-2 py-0.5 text-[10px] font-bold text-purple-800">
                    Architecture
                  </span>
                  <h3 className="text-sm font-bold text-zinc-900 mt-1">{leadership.techHead.name}</h3>
                  <p className="text-xs font-semibold text-purple-700">{leadership.techHead.role}</p>
                </div>
              </div>
              <p className="text-xs text-zinc-500 leading-relaxed">{leadership.techHead.bio}</p>
              <a
                href={`mailto:${leadership.techHead.email}`}
                className="flex items-center gap-1.5 text-xs font-bold text-purple-700 hover:text-purple-900 border-t border-zinc-100 pt-2"
              >
                <Mail className="h-3.5 w-3.5" />
                <span>{leadership.techHead.email}</span>
              </a>
            </div>
          </div>
        </div>
      )}

      {/* SUB-VIEW 4: ACHIEVEMENTS & PARTNER CLUBS */}
      {(activeSubTab === "achievements" || activeSubTab === "overview") && (
        <div className="space-y-6">
          <div>
            <h2 className="text-lg font-bold text-zinc-900 md:text-xl">
              Major Chapter Achievements & Community Awards
            </h2>
            <p className="text-xs text-zinc-500">
              Recognized nationally for excellence in student developer enablement.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {achievements.map((ach) => (
              <div key={ach.id} className="gdg-card overflow-hidden group">
                <div className="flex flex-col sm:flex-row">
                  <img
                    src={ach.image}
                    alt={ach.title}
                    className="h-40 w-full sm:w-44 object-cover ring-1 ring-zinc-200 group-hover:scale-102 transition-transform shrink-0"
                  />
                  <div className="p-4 flex flex-col justify-between flex-1">
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="rounded-md bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                          {ach.tag}
                        </span>
                        <span className="text-[10px] text-zinc-400">{ach.timeAgo}</span>
                      </div>
                      <h3 className="mt-2 text-sm font-bold text-zinc-900 group-hover:text-blue-600 transition">
                        {ach.title}
                      </h3>
                      <p className="mt-1 text-xs text-zinc-500 leading-relaxed line-clamp-3">
                        {ach.summary}
                      </p>
                    </div>

                    <span className="text-[10px] font-semibold text-zinc-400 mt-2">
                      Verified by {ach.source}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Strategic Club Partnerships */}
          <div className="space-y-3 pt-2">
            <div className="flex items-center gap-2">
              <Handshake className="h-4 w-4 text-blue-600" />
              <h3 className="text-sm font-bold text-zinc-900">
                Strategic Partnerships with 3 College Clubs
              </h3>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {partnerClubs.map((partner, i) => (
                <div key={i} className="gdg-card p-4 space-y-2">
                  <div className="flex items-center gap-3">
                    <img
                      src={partner.avatar}
                      alt={partner.name}
                      className="h-10 w-10 rounded-xl object-cover ring-1 ring-zinc-200"
                    />
                    <div>
                      <h4 className="text-xs font-bold text-zinc-900">{partner.name}</h4>
                      <span className="rounded bg-zinc-100 px-1.5 py-0.2 text-[9px] font-mono text-zinc-600">
                        {partner.shortName}
                      </span>
                    </div>
                  </div>
                  <p className="text-[11px] text-zinc-500">{partner.description}</p>
                  <div className="border-t border-zinc-100 pt-2 text-[10px] text-blue-700 font-semibold">
                    🤝 {partner.collaboration}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
