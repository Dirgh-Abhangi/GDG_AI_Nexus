import React, { useState, useEffect } from "react";

interface GDGNeuralLoaderProps {
  customMessage?: string;
  className?: string;
  size?: "sm" | "md" | "lg";
}

const PHASES = [
  "Connecting to GDG Neural Kernel...",
  "Scanning Chapter Handbook & Track Records...",
  "Querying verified GDG On Campus Database...",
  "Synthesizing response with <DevNexus />...",
];

export const GDGNeuralLoader: React.FC<GDGNeuralLoaderProps> = ({
  customMessage,
  className = "",
  size = "md",
}) => {
  const [phaseIndex, setPhaseIndex] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setPhaseIndex((prev) => (prev + 1) % PHASES.length);
    }, 2200);
    return () => clearInterval(interval);
  }, []);

  const sizeMap = {
    sm: {
      svgW: 32,
      svgH: 18,
      box: "p-2.5 gap-2.5",
      text: "text-[11px]",
      sub: "text-[9px]",
      iconBox: "h-7 w-7",
    },
    md: {
      svgW: 42,
      svgH: 24,
      box: "p-3.5 gap-3.5",
      text: "text-xs",
      sub: "text-[10px]",
      iconBox: "h-9 w-9",
    },
    lg: {
      svgW: 56,
      svgH: 32,
      box: "p-5 gap-4",
      text: "text-sm",
      sub: "text-xs",
      iconBox: "h-12 w-12",
    },
  };

  const { svgW, svgH, box, text, sub, iconBox } = sizeMap[size];

  return (
    <div
      className={`relative flex items-center rounded-2xl border border-zinc-200/90 bg-white/90 shadow-sm backdrop-blur-md overflow-hidden ${box} ${className}`}
    >
      {/* Animated Subtle Shimmer Bar across top */}
      <div className="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-[#EA4335] via-[#FBBC05] via-[#4285F4] to-[#34A853] animate-pulse" />

      {/* Left: GDG Official Colored Brackets Emblem with Live Scanning & Breathing Pulse */}
      <div
        className={`relative flex shrink-0 items-center justify-center rounded-xl bg-zinc-950 shadow-md ${iconBox} overflow-hidden`}
      >
        {/* Ambient colored background glow */}
        <div className="absolute inset-0 bg-gradient-to-tr from-blue-600/30 via-red-600/20 to-green-600/30 blur-xs" />

        {/* Scanning beam effect */}
        <div className="pointer-events-none absolute inset-x-0 h-1 bg-gradient-to-b from-blue-400 to-transparent opacity-80 animate-gdg-scan" />

        {/* GDG Brackets SVG with breathing glow */}
        <svg
          width={svgW * 0.75}
          height={svgH * 0.75}
          viewBox="0 0 44 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="relative z-10 animate-bracket-breathe"
        >
          {/* Left bracket: Red top, Yellow bottom */}
          <path
            d="M12.5 3.5L4.5 12"
            stroke="#EA4335"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M4.5 12L12.5 20.5"
            stroke="#FBBC05"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* Right bracket: Blue top, Green bottom */}
          <path
            d="M31.5 3.5L39.5 12"
            stroke="#4285F4"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M39.5 12L31.5 20.5"
            stroke="#34A853"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>

      {/* Right: Informational multi-step status */}
      <div className="flex flex-col min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className={`font-bold text-zinc-900 ${text} truncate`}>
            {customMessage || PHASES[phaseIndex]}
          </span>
          <span className="flex h-1.5 w-1.5 rounded-full bg-blue-500 animate-ping shrink-0" />
        </div>

        <div className="flex items-center gap-2 mt-1">
          {/* Google 4-color animated pulsing dots */}
          <div className="flex items-center gap-1">
            <span className="h-1.5 w-1.5 rounded-full bg-[#EA4335] animate-bounce [animation-delay:0ms]" />
            <span className="h-1.5 w-1.5 rounded-full bg-[#FBBC05] animate-bounce [animation-delay:150ms]" />
            <span className="h-1.5 w-1.5 rounded-full bg-[#4285F4] animate-bounce [animation-delay:300ms]" />
            <span className="h-1.5 w-1.5 rounded-full bg-[#34A853] animate-bounce [animation-delay:450ms]" />
          </div>
          <span className={`text-zinc-500 font-mono ${sub}`}>
            GDG Brain Engine • High Grounding
          </span>
        </div>
      </div>
    </div>
  );
};
