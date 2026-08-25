import React, { useState } from "react";
import {
  Bell,
  HelpCircle,
  ChevronDown,
  Calendar,
  Trophy,
  Users
} from "lucide-react";
import { BotLogo } from "../common/BotLogo";

interface NavbarProps {
  currentSection: string;
  onOpenChat: () => void;
  onOpenSearch: () => void;
  onOpenProfile: () => void;
  onNavigate: (section: string) => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  currentSection,
  onOpenChat,
  onOpenProfile,
  onNavigate,
}) => {
  const [showNotifications, setShowNotifications] = useState(false);
  const [season, setSeason] = useState("Season 2025/26");
  const [showSeasonDropdown, setShowSeasonDropdown] = useState(false);

  const notifications = [
    {
      id: 1,
      title: "Team NeuralForge took #1 Rank!",
      desc: "Scored 2,450 pts in Solution Challenge AI Track",
      time: "10m ago",
      icon: Trophy,
      color: "text-amber-500 bg-amber-50",
    },
    {
      id: 2,
      title: "Google Cloud GenAI Workshop in 2 days",
      desc: "Main Auditorium • 340+ members registered",
      time: "2h ago",
      icon: Calendar,
      color: "text-blue-500 bg-blue-50",
    },
    {
      id: 3,
      title: "New Matchmaking Requests",
      desc: "3 Fullstack developers looking for AI team members",
      time: "1d ago",
      icon: Users,
      color: "text-emerald-500 bg-emerald-50",
    },
  ];

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-zinc-200 bg-white/95 px-4 backdrop-blur md:px-6">
      {/* Left side: Section Title / Breadcrumb */}
      <div className="flex items-center gap-3">
        <div className="flex flex-col">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              GDG on Campus
            </span>
            <span className="text-zinc-300">/</span>
            <h1 className="text-base font-bold text-zinc-900 capitalize md:text-lg">
              {currentSection === "home"
                ? "Markets & Hackathons"
                : currentSection === "chat"
                ? "DevBot AI Assistant"
                : currentSection}
            </h1>
          </div>
          <p className="hidden text-[11px] text-zinc-500 md:block">
            Engineering Chapter • Google Developer Community
          </p>
        </div>
      </div>

      {/* Right side controls */}
      <div className="flex items-center gap-2.5 md:gap-3.5">
        {/* Quick Season Selector */}
        <div className="relative hidden sm:block">
          <button
            onClick={() => setShowSeasonDropdown(!showSeasonDropdown)}
            className="flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-zinc-50/80 px-3 py-1.5 text-xs font-medium text-zinc-700 transition hover:bg-zinc-100 hover:border-zinc-300"
          >
            <span>{season}</span>
            <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
          </button>

          {showSeasonDropdown && (
            <div className="absolute right-0 mt-1 w-44 rounded-xl border border-zinc-200 bg-white p-1 shadow-lg z-50 animate-in fade-in zoom-in-95">
              {["Season 2025/26", "Spring Hack Sprint '26", "Fall Semester '25"].map((item) => (
                <button
                  key={item}
                  onClick={() => {
                    setSeason(item);
                    setShowSeasonDropdown(false);
                  }}
                  className={`w-full text-left px-3 py-1.5 text-xs rounded-lg transition ${
                    season === item
                      ? "bg-blue-50 text-blue-700 font-semibold"
                      : "text-zinc-700 hover:bg-zinc-50"
                  }`}
                >
                  {item}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Notifications Button */}
        <div className="relative">
          <button
            onClick={() => setShowNotifications(!showNotifications)}
            className="relative rounded-full p-2 text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-800"
            title="Notifications"
          >
            <Bell className="h-4 w-4" />
            <span className="absolute top-1.5 right-1.5 flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-red-500"></span>
            </span>
          </button>

          {/* Notifications Dropdown */}
          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-zinc-200 bg-white p-3 shadow-xl z-50 animate-in fade-in slide-in-from-top-2">
              <div className="flex items-center justify-between border-b border-zinc-100 pb-2.5 px-1">
                <span className="text-xs font-bold text-zinc-900">Notifications</span>
                <span className="text-[10px] font-medium text-blue-600 hover:underline cursor-pointer">
                  Mark all as read
                </span>
              </div>
              <div className="mt-2 space-y-1.5 max-h-72 overflow-y-auto">
                {notifications.map((item) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.id}
                      className="flex items-start gap-2.5 rounded-xl p-2 transition hover:bg-zinc-50 cursor-pointer"
                    >
                      <div className={`p-1.5 rounded-lg shrink-0 ${item.color}`}>
                        <Icon className="h-3.5 w-3.5" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-semibold text-zinc-800 truncate">{item.title}</p>
                        <p className="text-[11px] text-zinc-500 line-clamp-1">{item.desc}</p>
                        <span className="text-[10px] text-zinc-400 mt-0.5 block">{item.time}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Help Icon */}
        <button
          onClick={() => onNavigate("about")}
          className="rounded-full p-2 text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-800"
          title="GDG Chapter Help & Support"
        >
          <HelpCircle className="h-4 w-4" />
        </button>

        {/* Modern Obsidian Glass "<DevNexus />" Button (Section 1) */}
        <button
          onClick={onOpenChat}
          className="group relative inline-flex items-center gap-2 overflow-hidden rounded-full bg-zinc-950 px-3.5 py-1.5 text-xs font-semibold text-white shadow-md border border-zinc-800 transition-all duration-300 hover:border-blue-500/60 hover:shadow-[0_0_15px_-3px_rgba(66,133,244,0.4)] hover:scale-[1.02] active:scale-95"
          title="Open <DevNexus /> AI"
        >
          {/* Animated light sweep / shining glare */}
          <div className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/15 to-transparent animate-shine-sweep" />

          {/* Glowing Status Dot */}
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-blue-500" />
          </span>

          {/* The `<>` Code Bracket Bot Logo */}
          <BotLogo size="xs" animated={true} className="transition-transform group-hover:scale-110" />

          {/* Niche Bot Name */}
          <span className="tracking-tight font-mono text-[11px] font-bold text-zinc-100 group-hover:text-white">
            &lt;DevNexus /&gt;
          </span>

          {/* High-tech Kernel Tag */}
          <span className="rounded bg-zinc-800/90 px-1.5 py-0.5 text-[9px] font-mono font-semibold text-blue-300 border border-zinc-700/50">
            v2.5
          </span>
        </button>

        {/* Profile Avatar Quick Button */}
        <button
          onClick={onOpenProfile}
          className="flex items-center gap-2 rounded-full border border-zinc-200 p-0.5 transition hover:ring-2 hover:ring-blue-100"
          title="Your GDG Profile"
        >
          <img
            src="https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150&auto=format&fit=crop&q=80"
            alt="User Avatar"
            className="h-8 w-8 rounded-full object-cover"
          />
        </button>
      </div>
    </header>
  );
};
