import React, { useState } from "react";
import {
  Users,
  ArrowRight,
  Sparkles,
  Zap,
  CheckCircle2,
  Layers,
  Code,
  Flame
} from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { CLUB_KNOWLEDGE_BASE } from "../../data/gdgData";
import { BotLogo } from "../common/BotLogo";

interface TechTracksViewProps {
  onOpenChatWithPrompt?: (prompt: string) => void;
}

// Enriched Domain Skills and Milestones
const TRACK_SKILL_DATA: Record<
  string,
  {
    skills: string[];
    tools: string[];
    milestones: { level: string; desc: string }[];
    diagnosticPrompt: string;
    roadmapPrompt: string;
    tagColor: string;
  }
> = {
  aiml: {
    skills: ["Gemini 2.5 API", "Vertex AI", "PyTorch", "RAG & Vector DBs", "Multi-Agent Systems"],
    tools: ["Colab Enterprise", "HuggingFace", "LangChain", "Weights & Biases"],
    milestones: [
      { level: "Beginner", desc: "Python, NumPy, Prompt Engineering & Gemini REST APIs" },
      { level: "Intermediate", desc: "Embeddings, RAG Pipelines & Fine-tuning LLMs" },
      { level: "Advanced", desc: "Multi-Agent Orchestration & Production ML Deployments" },
    ],
    diagnosticPrompt: "Give me a 3-question diagnostic skill assessment for the AI/ML track to see which GDG project squad I fit best in!",
    roadmapPrompt: "Generate a step-by-step 8-week AI/ML learning roadmap with Gemini API and Vertex AI for GDG On Campus.",
    tagColor: "bg-blue-50 text-blue-700 border-blue-200/80",
  },
  web: {
    skills: ["Next.js 15", "React 19", "TypeScript", "Tailwind CSS", "Serverless APIs", "WebSockets"],
    tools: ["Vite", "Prisma", "PostgreSQL", "Node.js", "Docker"],
    milestones: [
      { level: "Beginner", desc: "Modern JavaScript, TypeScript fundamentals & React Hooks" },
      { level: "Intermediate", desc: "Fullstack Next.js App Router, SSR & Database ORMs" },
      { level: "Advanced", desc: "Distributed Systems, Real-time WebSockets & Edge Performance" },
    ],
    diagnosticPrompt: "Give me a quick 3-question diagnostic test for the Web Development domain (React 19 & Next.js 15)!",
    roadmapPrompt: "Provide a comprehensive 6-week fullstack web roadmap focusing on Next.js 15, TypeScript, and modern APIs.",
    tagColor: "bg-emerald-50 text-emerald-700 border-emerald-200/80",
  },
  app: {
    skills: ["Flutter 3", "Dart", "Firebase", "Jetpack Compose", "Offline-first Sync"],
    tools: ["Android Studio", "Flutter DevTools", "Google Play Console", "Bloc / Riverpod"],
    milestones: [
      { level: "Beginner", desc: "Dart basics, Flutter Widget tree & Layouts" },
      { level: "Intermediate", desc: "State management (Bloc/Riverpod) & Firebase Auth/Firestore" },
      { level: "Advanced", desc: "Native Platform Channels, CI/CD for Mobile & Offline Cache" },
    ],
    diagnosticPrompt: "Test my Flutter & Mobile development skills with a 3-question quiz for the GDG App Dev team!",
    roadmapPrompt: "What is the recommended roadmap to build cross-platform mobile apps with Flutter 3 and Firebase for GDG hackathons?",
    tagColor: "bg-cyan-50 text-cyan-700 border-cyan-200/80",
  },
  cloud: {
    skills: ["Google Cloud (GCP)", "Kubernetes (GKE)", "Docker", "CI/CD Actions", "Terraform"],
    tools: ["Cloud Run", "Artifact Registry", "Prometheus", "Grafana", "Cloud Build"],
    milestones: [
      { level: "Beginner", desc: "Linux CLI, Docker containerization & GCP Cloud Run basics" },
      { level: "Intermediate", desc: "GKE Clusters, Helm Charts & automated GitHub Actions CI/CD" },
      { level: "Advanced", desc: "Multi-cloud architecture, Terraform IaC & Cloud Security" },
    ],
    diagnosticPrompt: "Give me a 3-question Cloud & DevOps diagnostic test covering Docker, Kubernetes, and GCP!",
    roadmapPrompt: "How can I earn Google Cloud Skill Badges and prepare for the Cloud Study Jam with GDG?",
    tagColor: "bg-amber-50 text-amber-700 border-amber-200/80",
  },
  cyber: {
    skills: ["Ethical Hacking", "CTF Challenges", "OWASP Top 10", "Network Forensics", "Cryptography"],
    tools: ["Wireshark", "Burp Suite", "Kali Linux", "Metasploit", "Nmap"],
    milestones: [
      { level: "Beginner", desc: "Networking protocols (TCP/IP), Linux security & Web fundamentals" },
      { level: "Intermediate", desc: "Web app pentesting, Burp Suite & CTF binary exploitation" },
      { level: "Advanced", desc: "Cloud threat modeling, zero-trust architectures & incident response" },
    ],
    diagnosticPrompt: "Test my cybersecurity skills with a 3-question CTF & web vulnerability challenge!",
    roadmapPrompt: "What is the training syllabus for the GDG Cybersecurity CTF team and ethical hacking workshops?",
    tagColor: "bg-red-50 text-red-700 border-red-200/80",
  },
  design: {
    skills: ["Material Design 3", "Figma Prototyping", "Design Systems", "Usability Testing", "Motion UI"],
    tools: ["Figma", "FigJam", "Adobe Illustrator", "LottieFiles", "Spline 3D"],
    milestones: [
      { level: "Beginner", desc: "Visual hierarchy, typography, color theory & Figma auto-layout" },
      { level: "Intermediate", desc: "Interactive prototyping, Material Design 3 tokens & user flows" },
      { level: "Advanced", desc: "Complex enterprise design systems & accessibility audits (WCAG)" },
    ],
    diagnosticPrompt: "Challenge my UI/UX knowledge with a 3-question design test on Material Design 3 and usability!",
    roadmapPrompt: "Give me a step-by-step roadmap to become a UI/UX lead in GDG and master Material Design 3.",
    tagColor: "bg-purple-50 text-purple-700 border-purple-200/80",
  },
};

export const TechTracksView: React.FC<TechTracksViewProps> = ({ onOpenChatWithPrompt }) => {
  const { domainTeams } = CLUB_KNOWLEDGE_BASE;
  const [selectedFilter, setSelectedFilter] = useState<string>("all");
  const [activeTabMap, setActiveTabMap] = useState<Record<string, "skills" | "milestones">>({});

  const filterOptions = [
    { id: "all", label: "All 6 Domains" },
    { id: "aiml", label: "🤖 AI & ML" },
    { id: "web", label: "🕸️ Web Dev" },
    { id: "app", label: "📱 Mobile App" },
    { id: "cloud", label: "☁️ Cloud & DevOps" },
    { id: "cyber", label: "🛡️ Cybersecurity" },
    { id: "design", label: "🎨 UI/UX Design" },
  ];

  const filteredTeams = selectedFilter === "all"
    ? domainTeams
    : domainTeams.filter((t) => t.id === selectedFilter);

  const toggleTab = (teamId: string, tab: "skills" | "milestones") => {
    setActiveTabMap((prev) => ({ ...prev, [teamId]: tab }));
  };

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-6 md:flex-row md:items-end"
      >
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-600 shadow-2xs">
              Technical Specializations
            </span>
            <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-[10px] font-bold text-blue-800">
              6 Core Domains • 150+ Devs
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold text-zinc-900 md:text-3xl">
            Explore GDG <span className="google-gradient-text">Domain Teams & Skills Matrix</span>
          </h1>
          <p className="mt-1 text-xs text-zinc-500 md:text-sm">
            Learn industry-standard stacks, level up through milestone roadmaps, and test your knowledge directly with &lt;DevNexus /&gt;.
          </p>
        </div>

        {/* Global AI Skill Advisor CTA */}
        <motion.button
          whileHover={{ scale: 1.03 }}
          whileTap={{ scale: 0.97 }}
          onClick={() => {
            if (onOpenChatWithPrompt) {
              onOpenChatWithPrompt("I'm not sure which domain track suits me best. Can you evaluate my current skills and recommend the best GDG track?");
            }
          }}
          className="flex items-center gap-2 rounded-xl bg-zinc-950 px-4 py-2.5 text-xs font-bold text-white shadow-md hover:bg-zinc-800 transition"
        >
          <BotLogo size="xs" animated={true} />
          <span>Ask &lt;DevNexus /&gt; to Match My Skills</span>
        </motion.button>
      </motion.div>

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-zinc-100 pb-2">
        {filterOptions.map((f) => (
          <button
            key={f.id}
            onClick={() => setSelectedFilter(f.id)}
            className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              selectedFilter === f.id
                ? "bg-blue-600 text-white shadow-xs"
                : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {/* Grid of Domain Teams with Motion Stagger */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
        <AnimatePresence>
          {filteredTeams.map((team, idx) => {
            const skillMeta = TRACK_SKILL_DATA[team.id] || TRACK_SKILL_DATA.aiml;
            const currentTab = activeTabMap[team.id] || "skills";

            return (
              <motion.div
                key={team.id}
                layout
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.95 }}
                transition={{ duration: 0.3, delay: idx * 0.05 }}
                className="gdg-card group flex flex-col justify-between p-5 hover:border-blue-300 transition"
              >
                <div>
                  {/* Lead Avatar & Member Count */}
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <div className="relative">
                        <img
                          src={team.leadAvatar}
                          alt={team.lead}
                          className="h-12 w-12 rounded-2xl object-cover ring-2 ring-zinc-100 shadow-2xs group-hover:scale-105 transition-transform"
                        />
                        <span className="absolute -bottom-1 -right-1 h-3.5 w-3.5 rounded-full bg-emerald-500 ring-2 ring-white" />
                      </div>
                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider text-blue-600">
                          Domain Lead
                        </span>
                        <h3 className="text-sm font-bold text-zinc-900">{team.lead}</h3>
                      </div>
                    </div>

                    <div className="flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-0.5 text-[10px] font-bold text-zinc-700">
                      <Users className="h-3 w-3 text-zinc-500" />
                      <span>{team.membersCount} devs</span>
                    </div>
                  </div>

                  {/* Team Title & Focus */}
                  <h2 className="mt-4 text-base font-bold text-zinc-900 group-hover:text-blue-600 transition">
                    {team.name}
                  </h2>
                  <p className="mt-1.5 text-xs text-zinc-500 leading-relaxed">
                    {team.focus}
                  </p>

                  {/* Sub-tabs: Skills vs Milestones */}
                  <div className="mt-4 flex items-center gap-1 rounded-xl bg-zinc-100/80 p-1">
                    <button
                      onClick={() => toggleTab(team.id, "skills")}
                      className={`flex-1 rounded-lg py-1 text-center text-[11px] font-bold transition ${
                        currentTab === "skills"
                          ? "bg-white text-zinc-900 shadow-2xs"
                          : "text-zinc-500 hover:text-zinc-800"
                      }`}
                    >
                      Core Skills & Tools
                    </button>
                    <button
                      onClick={() => toggleTab(team.id, "milestones")}
                      className={`flex-1 rounded-lg py-1 text-center text-[11px] font-bold transition ${
                        currentTab === "milestones"
                          ? "bg-white text-zinc-900 shadow-2xs"
                          : "text-zinc-500 hover:text-zinc-800"
                      }`}
                    >
                      Roadmap Levels
                    </button>
                  </div>

                  {/* Tab 1: Skills & Tools Pills */}
                  {currentTab === "skills" && (
                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.2 }}
                      className="mt-3 space-y-2.5"
                    >
                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                          Mastered Skills:
                        </span>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {skillMeta.skills.map((skill, sIdx) => (
                            <button
                              key={sIdx}
                              onClick={() => {
                                if (onOpenChatWithPrompt) {
                                  onOpenChatWithPrompt(`Tell me how ${skill} is applied in the ${team.name} track and how I can learn it.`);
                                }
                              }}
                              className="rounded-lg border border-zinc-200 bg-white px-2 py-0.5 text-[10px] font-medium text-zinc-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 transition"
                              title={`Ask DevNexus about ${skill}`}
                            >
                              {skill}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                          Toolchain & Platforms:
                        </span>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {skillMeta.tools.map((tool, tIdx) => (
                            <span
                              key={tIdx}
                              className="rounded-md bg-zinc-50 px-2 py-0.5 text-[10px] font-mono text-zinc-600 border border-zinc-200/60"
                            >
                              {tool}
                            </span>
                          ))}
                        </div>
                      </div>
                    </motion.div>
                  )}

                  {/* Tab 2: Roadmaps Milestones */}
                  {currentTab === "milestones" && (
                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.2 }}
                      className="mt-3 space-y-2"
                    >
                      {skillMeta.milestones.map((m, mIdx) => (
                        <div
                          key={mIdx}
                          className="rounded-xl border border-zinc-100 bg-zinc-50/70 p-2 text-xs"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-zinc-800 text-[11px] flex items-center gap-1">
                              <span className="h-1.5 w-1.5 rounded-full bg-blue-500" />
                              {m.level} Level
                            </span>
                            <span className="text-[10px] font-mono text-zinc-400">Phase {mIdx + 1}</span>
                          </div>
                          <p className="mt-1 text-[11px] text-zinc-600 leading-snug">
                            {m.desc}
                          </p>
                        </div>
                      ))}
                    </motion.div>
                  )}

                  {/* Flagship Chapter Project */}
                  <div className="mt-4 rounded-xl bg-gradient-to-r from-blue-50/60 to-indigo-50/40 border border-blue-100 p-2.5 text-xs text-zinc-700">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-semibold text-zinc-500">Flagship Chapter Project:</span>
                      <span className="rounded-full bg-blue-600/10 px-1.5 py-0.2 text-[9px] font-bold font-mono text-blue-700">
                        Production
                      </span>
                    </div>
                    <span className="font-bold text-blue-900 mt-1 block">🚀 {team.topRepo}</span>
                  </div>
                </div>

                {/* Card Action Buttons */}
                <div className="mt-5 border-t border-zinc-100 pt-3 space-y-2">
                  {/* Skill Quiz with DevNexus */}
                  <button
                    onClick={() => {
                      if (onOpenChatWithPrompt) {
                        onOpenChatWithPrompt(skillMeta.diagnosticPrompt);
                      }
                    }}
                    className="w-full flex items-center justify-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50/70 py-2 text-xs font-bold text-blue-700 hover:bg-blue-100 transition active:scale-98"
                  >
                    <BotLogo size="xs" />
                    <span>⚡ Test My {team.name.split(" ")[0]} Skills</span>
                  </button>

                  <div className="flex items-center justify-between">
                    <button
                      onClick={() => {
                        if (onOpenChatWithPrompt) {
                          onOpenChatWithPrompt(skillMeta.roadmapPrompt);
                        }
                      }}
                      className="text-xs font-semibold text-zinc-600 hover:text-zinc-900 transition flex items-center gap-1"
                    >
                      <Sparkles className="h-3 w-3 text-amber-500" />
                      <span>Full Roadmap</span>
                    </button>

                    <button
                      onClick={() => {
                        if (onOpenChatWithPrompt) {
                          onOpenChatWithPrompt(`I want to register and join the ${team.name} domain led by ${team.lead}! How do I begin?`);
                        }
                      }}
                      className="flex items-center gap-1 rounded-xl bg-zinc-950 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-zinc-800 transition active:scale-95 shadow-xs"
                    >
                      <span>Join Track</span>
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </div>
  );
};
