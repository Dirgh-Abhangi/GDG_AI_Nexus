import React from "react";

interface GDGLogoProps {
  size?: "sm" | "md" | "lg" | "xl";
  showText?: boolean;
  chapterText?: string;
  className?: string;
}

export const GDGLogo: React.FC<GDGLogoProps> = ({
  size = "md",
  showText = true,
  chapterText = "on Campus",
  className = ""
}) => {
  const sizeMap = {
    sm: { icon: "h-5 w-8", text: "text-sm", sub: "text-[10px]" },
    md: { icon: "h-7 w-11", text: "text-base", sub: "text-xs" },
    lg: { icon: "h-9 w-14", text: "text-lg", sub: "text-xs" },
    xl: { icon: "h-12 w-20", text: "text-2xl", sub: "text-sm" },
  };

  const { icon, text, sub } = sizeMap[size];

  return (
    <div className={`flex items-center gap-2.5 select-none ${className}`}>
      {/* Official Google Brackets Emblem */}
      <svg
        className={`${icon} shrink-0`}
        viewBox="0 0 44 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* Left bracket: Red top, Yellow bottom */}
        <path
          d="M12.5 3.5L4.5 12L12.5 20.5"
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
          d="M31.5 3.5L39.5 12L31.5 20.5"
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

      {showText && (
        <div className="flex flex-col leading-tight">
          <div className={`font-semibold tracking-tight text-zinc-900 ${text} flex items-center gap-1.5`}>
            <span>GDG</span>
            {chapterText && (
              <span className="font-normal text-zinc-600">{chapterText}</span>
            )}
          </div>
          <span className={`text-zinc-500 font-medium ${sub}`}>
            Campus Chapter
          </span>
        </div>
      )}
    </div>
  );
};

export const GoogleSparkleIcon = ({ className = "w-4 h-4" }: { className?: string }) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path
      d="M12 2L14.2 9.8L22 12L14.2 14.2L12 22L9.8 14.2L2 12L9.8 9.8L12 2Z"
      fill="currentColor"
    />
  </svg>
);
