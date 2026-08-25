import React from "react";

export interface BotLogoProps {
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  variant?: "plain" | "badge" | "glow" | "minimal";
  showSlash?: boolean;
  showCursor?: boolean;
  animated?: boolean;
  className?: string;
}

export const BotLogo: React.FC<BotLogoProps> = ({
  size = "md",
  variant = "plain",
  showSlash = false,
  showCursor = false,
  animated = false,
  className = "",
}) => {
  const sizeMap = {
    xs: {
      svgW: 22,
      svgH: 14,
      stroke: 2.8,
      container: "h-5 w-6",
      badge: "h-6 px-2 rounded-lg gap-1",
      text: "text-[10px]",
    },
    sm: {
      svgW: 28,
      svgH: 18,
      stroke: 3.2,
      container: "h-6 w-8",
      badge: "h-7 px-2.5 rounded-xl gap-1.5",
      text: "text-xs",
    },
    md: {
      svgW: 36,
      svgH: 22,
      stroke: 3.6,
      container: "h-8 w-10",
      badge: "h-9 px-3 rounded-xl gap-2",
      text: "text-sm",
    },
    lg: {
      svgW: 46,
      svgH: 28,
      stroke: 4.2,
      container: "h-11 w-14",
      badge: "h-12 px-4 rounded-2xl gap-2.5",
      text: "text-base",
    },
    xl: {
      svgW: 64,
      svgH: 38,
      stroke: 4.8,
      container: "h-16 w-20",
      badge: "h-16 px-5 rounded-3xl gap-3",
      text: "text-xl",
    },
  };

  const { svgW, svgH, stroke, container, badge } = sizeMap[size];

  const svgContent = (
    <svg
      width={svgW}
      height={svgH}
      viewBox="0 0 44 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 ${animated ? "animate-bracket-breathe" : ""} transition-transform`}
    >
      <defs>
        {/* Glow Filters for GDG Colors */}
        <filter id="botGlowRed" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="0" stdDeviation="1.5" floodColor="#EA4335" floodOpacity="0.6" />
        </filter>
        <filter id="botGlowBlue" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="0" stdDeviation="1.5" floodColor="#4285F4" floodOpacity="0.6" />
        </filter>
      </defs>

      {/* LEFT CODE BRACKET '<' */}
      {/* Top half: Google Red */}
      <path
        d="M13 4L4 12"
        stroke="#EA4335"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeLinejoin="round"
        filter="url(#botGlowRed)"
      />
      {/* Bottom half: Google Yellow */}
      <path
        d="M4 12L13 20"
        stroke="#FBBC05"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* CENTER SLASH or CURSOR */}
      {showSlash && (
        <path
          d="M24 3L20 21"
          stroke="#94A3B8"
          strokeWidth={stroke - 0.8}
          strokeLinecap="round"
        />
      )}

      {showCursor && (
        <circle
          cx="22"
          cy="12"
          r="2"
          fill="#4285F4"
          className="animate-pulse"
        />
      )}

      {/* RIGHT CODE BRACKET '>' */}
      {/* Top half: Google Blue */}
      <path
        d="M31 4L40 12"
        stroke="#4285F4"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeLinejoin="round"
        filter="url(#botGlowBlue)"
      />
      {/* Bottom half: Google Green */}
      <path
        d="M40 12L31 20"
        stroke="#34A853"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );

  if (variant === "badge") {
    return (
      <div
        className={`relative inline-flex items-center justify-center overflow-hidden bg-zinc-950 border border-zinc-800 shadow-md ${badge} ${className}`}
      >
        {/* Subtle shine sweep */}
        <div className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/10 to-transparent animate-shine-sweep" />
        {svgContent}
      </div>
    );
  }

  if (variant === "glow") {
    return (
      <div className={`relative inline-flex items-center justify-center ${container} ${className}`}>
        {/* Ambient colored backdrop halo */}
        <div className="absolute -inset-1 rounded-full bg-gradient-to-r from-red-500/20 via-yellow-500/20 via-blue-500/20 to-green-500/20 blur-sm animate-pulse-live" />
        <div className="relative flex items-center justify-center">
          {svgContent}
        </div>
      </div>
    );
  }

  return (
    <div className={`inline-flex items-center justify-center ${container} ${className}`}>
      {svgContent}
    </div>
  );
};
