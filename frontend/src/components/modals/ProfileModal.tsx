import React from "react";
import { X, Award, ShieldCheck, Flame, Sparkles, CheckCircle2, TrendingUp } from "lucide-react";
import { motion } from "motion/react";
import { STUDENT_PROFILE, profileSummary } from "../../data/profile";
import { BotLogo } from "../common/BotLogo";

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenChatWithPrompt?: (prompt: string) => void;
}

const SKILL_MASTERY_LIST = [
  { name: "Python & PyTorch", level: 92, status: "Advanced", color: "from-blue-500 to-indigo-600" },
  { name: "React 19 & Next.js 15", level: 88, status: "Advanced", color: "from-emerald-500 to-teal-600" },
  { name: "Google Cloud Platform (GCP)", level: 78, status: "Proficient", color: "from-amber-500 to-yellow-500" },
  { name: "Flutter 3 & Dart", level: 70, status: "Proficient", color: "from-cyan-500 to-blue-500" },
  { name: "Docker & Kubernetes", level: 65, status: "Intermediate", color: "from-purple-500 to-indigo-500" },
];

export const ProfileModal: React.FC<ProfileModalProps> = ({
  isOpen,
  onClose,
  onOpenChatWithPrompt,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4 backdrop-blur-xs animate-in fade-in">
      <motion.div
        initial={{ opacity: 0, scale: 0.94, y: 15 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.94, y: 15 }}
        transition={{ duration: 0.25, ease: "easeOut" }}
        className="w-full max-w-lg max-h-[90vh] overflow-y-auto rounded-3xl border border-zinc-200 bg-white shadow-2xl"
      >
        {/* Header Cover */}
        <div className="relative h-24 bg-gradient-to-r from-blue-600 via-indigo-600 to-emerald-500 p-4">
          <button
            onClick={onClose}
            className="absolute top-3 right-3 rounded-full bg-white/20 p-1.5 text-white backdrop-blur hover:bg-white/30 transition"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Profile Card Content */}
        <div className="relative px-6 pb-6 pt-0">
          {/* Avatar floating */}
          <div className="-mt-12 flex items-end justify-between">
            <div className="relative">
              <img
                src={STUDENT_PROFILE.avatar}
                alt={STUDENT_PROFILE.fullName}
                className="h-20 w-20 rounded-2xl object-cover ring-4 ring-white shadow-md"
              />
              <span className="absolute bottom-1 right-1 h-3.5 w-3.5 rounded-full bg-emerald-500 ring-2 ring-white" />
            </div>

            <div className="flex gap-2">
              <span className="rounded-full bg-blue-50 border border-blue-200/80 px-3 py-1 text-xs font-bold text-blue-700">
                Verified Student Developer
              </span>
            </div>
          </div>

          <div className="mt-3">
            <h2 className="text-lg font-bold text-zinc-900">
              {STUDENT_PROFILE.fullName}
            </h2>
            <p className="text-xs text-zinc-500">{profileSummary()}</p>
            <p className="mt-1.5 text-[10px] leading-relaxed text-zinc-400">
              &lt;DevNexus /&gt; uses your verified student profile data to personalize responses and assist with event registrations.
            </p>
          </div>

          {/* Stats Bar */}
          <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl border border-zinc-100 bg-zinc-50 p-3 text-center text-xs">
            <div>
              <span className="text-[10px] text-zinc-400">Events Attended</span>
              <p className="font-mono text-sm font-bold text-zinc-900">
                {STUDENT_PROFILE.eventsAttended}
              </p>
            </div>
            <div>
              <span className="text-[10px] text-zinc-400">GCP Skill Badges</span>
              <p className="font-mono text-sm font-bold text-blue-600">
                {STUDENT_PROFILE.skillBadges} Earned
              </p>
            </div>
            <div>
              <span className="text-[10px] text-zinc-400">Hackathon Elo</span>
              <p className="font-mono text-sm font-bold text-emerald-600">
                {STUDENT_PROFILE.elo.toLocaleString()}
              </p>
            </div>
          </div>

          {/* Interactive Skill Mastery Tracker */}
          <div className="mt-5 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 flex items-center gap-1.5">
                <TrendingUp className="h-3.5 w-3.5 text-blue-600" />
                Verified Skill Mastery
              </span>
              <span className="text-[10px] font-mono font-semibold text-zinc-400">
                Avg: 79% Mastery
              </span>
            </div>

            <div className="space-y-2.5 rounded-2xl border border-zinc-100 bg-zinc-50/60 p-3.5">
              {SKILL_MASTERY_LIST.map((skill, idx) => (
                <div key={idx} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-zinc-800">{skill.name}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-medium text-zinc-500">{skill.status}</span>
                      <span className="font-mono font-bold text-zinc-900 text-[11px]">{skill.level}%</span>
                    </div>
                  </div>
                  {/* Animated Progress Bar */}
                  <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${skill.level}%` }}
                      transition={{ duration: 0.8, delay: idx * 0.1, ease: "easeOut" }}
                      className={`h-full rounded-full bg-gradient-to-r ${skill.color}`}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Active Registrations */}
          <div className="mt-5 space-y-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-400">
              Active Registered Events
            </span>
            <div className="rounded-xl border border-zinc-200 bg-white p-3 shadow-2xs space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <Flame className="h-4 w-4 text-emerald-500" />
                  <span className="font-bold text-zinc-900">
                    Google Solution Challenge 2026 Sprint
                  </span>
                </div>
                <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                  Confirmed
                </span>
              </div>
              <p className="text-[11px] text-zinc-500">
                Team NeuralForge • Track: Generative AI • Starts in 18 days
              </p>
            </div>
          </div>

          {/* Earned Badges */}
          <div className="mt-4 space-y-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-400">
              Certificates & Badges
            </span>
            <div className="flex flex-wrap gap-2">
              <span className="flex items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>Google Cloud Study Jam '26</span>
              </span>
              <span className="flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-700">
                <Award className="h-3.5 w-3.5" />
                <span>SpeedCode Round 3 Top 10</span>
              </span>
            </div>
          </div>

          {/* Action buttons */}
          <div className="mt-6 flex items-center justify-end gap-2 border-t border-zinc-100 pt-4">
            <button
              onClick={onClose}
              className="rounded-xl border border-zinc-200 px-4 py-2 text-xs font-semibold text-zinc-600 hover:bg-zinc-50 transition"
            >
              Close
            </button>
            <button
              onClick={() => {
                if (onOpenChatWithPrompt) {
                  onOpenChatWithPrompt("Generate a personalized study roadmap for me based on my current badges, skill mastery levels, and hackathon profile.");
                }
                onClose();
              }}
              className="flex items-center gap-2 rounded-xl bg-zinc-950 px-4 py-2 text-xs font-bold text-white shadow-md hover:bg-zinc-800 transition active:scale-95"
            >
              <BotLogo size="xs" animated={true} />
              <span>Ask &lt;DevNexus /&gt; for Roadmap</span>
            </button>
          </div>
        </div>
      </motion.div>
    </div>
  );
};
