import React, { useEffect, useState } from "react";
import { ArrowRight, X, Clock, Flame } from "lucide-react";
import confetti from "canvas-confetti";
import { BotLogo } from "../common/BotLogo";

interface TopBannerProps {
  onRegisterClick?: () => void;
}

export const TopBanner: React.FC<TopBannerProps> = ({ onRegisterClick }) => {
  const [isVisible, setIsVisible] = useState(true);

  // Countdown timer
  const [timeLeft, setTimeLeft] = useState({
    days: 21,
    hours: 8,
    minutes: 34,
    seconds: 12,
  });

  useEffect(() => {
    const timer = setInterval(() => {
      setTimeLeft((prev) => {
        if (prev.seconds > 0) return { ...prev, seconds: prev.seconds - 1 };
        if (prev.minutes > 0) return { ...prev, minutes: 59, seconds: 59 };
        if (prev.hours > 0) return { ...prev, hours: prev.hours - 1, minutes: 59, seconds: 59 };
        if (prev.days > 0) return { ...prev, days: prev.days - 1, hours: 23, minutes: 59, seconds: 59 };
        return prev;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, []);

  if (!isVisible) return null;

  const handleQuickRegister = () => {
    confetti({
      particleCount: 80,
      spread: 60,
      origin: { y: 0.1 },
      colors: ["#4285F4", "#EA4335", "#FBBC05", "#34A853"],
    });
    if (onRegisterClick) onRegisterClick();
  };

  const format2 = (n: number) => String(n).padStart(2, "0");

  return (
    <aside
      aria-label="Event Registration Countdown"
      className="relative z-20 flex w-full flex-col overflow-hidden bg-gradient-to-r from-zinc-950 via-slate-900 to-blue-950 text-white shadow-md transition-all"
    >
      {/* Top Content Row */}
      <div className="flex w-full items-center justify-between px-4 py-2 text-xs md:text-[13px]">
        <div className="mx-auto flex flex-wrap items-center justify-center gap-x-3 gap-y-1.5 text-center font-medium">
          {/* Flame Icon with subtle badge */}
          <div className="flex items-center gap-1.5 font-bold text-amber-400">
            <Flame className="h-4 w-4 fill-amber-400 text-amber-400 animate-bounce" />
            <span className="text-white">Flagship Workshop:</span>
          </div>

          <span className="font-semibold text-blue-100">
            Intro to GenAI Workshop (Sept 15) & Cloud Study Jam (Sept 20)
          </span>

          {/* Live Timer Pill with Glassmorphism */}
          <div className="inline-flex items-center gap-1.5 rounded-full border border-blue-400/30 bg-blue-500/15 px-3 py-0.5 font-mono text-xs font-bold text-blue-200 shadow-inner backdrop-blur-xs">
            <Clock className="h-3.5 w-3.5 text-blue-300" />
            <span className="tnum">
              {timeLeft.days}d {format2(timeLeft.hours)}:{format2(timeLeft.minutes)}:{format2(timeLeft.seconds)}
            </span>
          </div>

          <span className="hidden text-zinc-500 md:inline">•</span>

          <span className="text-zinc-300 font-medium">
            Recruitment Window: <strong className="font-bold text-emerald-400">Sept 1–15, 2025</strong>
          </span>

          {/* Contrast Button */}
          <button
            onClick={handleQuickRegister}
            className="ml-2 inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-extrabold text-zinc-950 shadow-sm transition hover:bg-blue-50 hover:shadow active:scale-95"
          >
            <BotLogo size="xs" />
            <span>RSVP / Apply</span>
            <ArrowRight className="h-3 w-3 text-zinc-800" />
          </button>
        </div>

        {/* Dismiss Button */}
        <button
          onClick={() => setIsVisible(false)}
          className="relative z-10 ml-2 rounded-full p-1 text-zinc-400 transition hover:bg-white/10 hover:text-white"
          title="Dismiss announcement"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Signature Google 4-Color Gradient Hairline */}
      <div className="h-[2px] w-full bg-gradient-to-r from-[#4285F4] via-[#EA4335] via-[#FBBC05] to-[#34A853]" />
    </aside>
  );
};
