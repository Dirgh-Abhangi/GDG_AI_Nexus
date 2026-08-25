import React, { useState } from "react";
import {
  Home,
  Trophy,
  Layers,
  Calendar,
  Users,
  Info,
  Newspaper,
  Settings,
  HelpCircle,
  Search,
  ChevronDown,
  ChevronRight,
  Zap,
  Flame,
  Award,
  Code2,
  MessageSquare
} from "lucide-react";
import { GDGLogo } from "../common/GDGLogo";
import { BotLogo } from "../common/BotLogo";

interface SidebarProps {
  activeTab: string;
  onSelectTab: (tabId: string) => void;
  onOpenSearch: () => void;
  onOpenProfile: () => void;
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onSelectTab,
  onOpenSearch,
  onOpenProfile,
  isCollapsed = false,
  onToggleCollapse,
}) => {
  const [hackathonOpen, setHackathonOpen] = useState(true);

  const mainMenus = [
    { id: "home", label: "Home", icon: Home },
    {
      id: "hackathons",
      label: "Hackathons & Contests",
      icon: Trophy,
      hasSub: true,
      isOpen: hackathonOpen,
      toggle: () => setHackathonOpen(!hackathonOpen),
      subItems: [
        { id: "hackathons-all", label: "Hackathon Sprints" },
        { id: "hackathons-cp", label: "CP Leaderboard" },
        { id: "hackathons-sol", label: "Solution Challenge" },
      ],
    },
    { id: "tracks", label: "Tech Tracks", icon: Layers },
    { id: "showcase", label: "Projects Showcase", icon: Code2 },
    { id: "achievements", label: "GDG Achievements", icon: Award },
  ];

  const analysisTools = [
    { id: "events", label: "Events & Calendar", icon: Calendar },
    { id: "roadmaps", label: "Roadmaps & Study Jams", icon: Flame },
  ];

  const communityMenus = [
    {
      id: "chat",
      label: "<DevNexus /> Assistant",
      icon: MessageSquare,
      badge: "v2.5",
      isAi: true,
    },
    { id: "team", label: "Team Members", icon: Users },
    { id: "about", label: "About Chapter", icon: Info },
    { id: "news", label: "Latest News", icon: Newspaper },
  ];

  return (
    <aside
      aria-label="Sidebar Navigation"
      className={`flex h-screen flex-col justify-between border-r border-zinc-200 bg-white transition-all duration-300 select-none ${
        isCollapsed ? "w-20" : "w-64"
      }`}
    >
      {/* Top Header & Search */}
      <div className="flex flex-col">
        <div className="flex h-16 items-center justify-between border-b border-zinc-100 px-4">
          <GDGLogo size="sm" showText={!isCollapsed} />
          {onToggleCollapse && (
            <button
              onClick={onToggleCollapse}
              className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-600"
              title="Toggle sidebar"
            >
              <ChevronRight
                className={`h-4 w-4 transition-transform ${
                  isCollapsed ? "" : "rotate-180"
                }`}
              />
            </button>
          )}
        </div>

        {/* Search trigger box */}
        {!isCollapsed ? (
          <div className="px-3 pt-3 pb-2">
            <button
              onClick={onOpenSearch}
              className="flex w-full items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50/70 px-3 py-2 text-xs text-zinc-500 transition hover:bg-zinc-100 hover:border-zinc-300"
            >
              <div className="flex items-center gap-2">
                <Search className="h-3.5 w-3.5 text-zinc-400" />
                <span>Search anything...</span>
              </div>
              <kbd className="rounded bg-white border border-zinc-200 px-1.5 py-0.5 text-[10px] font-mono text-zinc-500 shadow-2xs">
                ⌘F
              </kbd>
            </button>
          </div>
        ) : (
          <div className="flex justify-center py-2">
            <button
              onClick={onOpenSearch}
              className="rounded-xl border border-zinc-200 p-2 text-zinc-500 hover:bg-zinc-100"
              title="Search"
            >
              <Search className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {/* Navigation Links Scrollable Body */}
      <div className="flex-1 overflow-y-auto px-3 py-2 space-y-5">
        {/* MAIN MENUS */}
        <div>
          {!isCollapsed && (
            <p className="px-2 pb-1.5 text-[10px] font-bold tracking-wider text-zinc-400 uppercase">
              Main Menus
            </p>
          )}
          <nav className="space-y-0.5" aria-label="Main Menu">
            {mainMenus.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id || (item.hasSub && activeTab.startsWith("hackathons"));

              return (
                <div key={item.id}>
                  <button
                    onClick={() => {
                      if (item.hasSub) {
                        item.toggle?.();
                      }
                      onSelectTab(item.id === "hackathons" ? "hackathons-all" : item.id);
                    }}
                    className={`group flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs font-medium transition-all ${
                      isActive
                        ? "bg-zinc-900 text-white font-semibold shadow-xs"
                        : "text-zinc-600 hover:bg-zinc-100/80 hover:text-zinc-900"
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon
                        className={`h-4 w-4 transition-colors ${
                          isActive ? "text-blue-400" : "text-zinc-400 group-hover:text-zinc-700"
                        }`}
                      />
                      {!isCollapsed && <span>{item.label}</span>}
                    </div>

                    {!isCollapsed && item.hasSub && (
                      <ChevronDown
                        className={`h-3.5 w-3.5 transition-transform ${
                          item.isOpen ? "rotate-0" : "-rotate-90"
                        } ${isActive ? "text-zinc-300" : "text-zinc-400"}`}
                      />
                    )}
                  </button>

                  {/* Submenu for Hackathons & Contests */}
                  {!isCollapsed && item.hasSub && item.isOpen && (
                    <div className="ml-7 mt-1 border-l-2 border-zinc-100 pl-2 space-y-0.5">
                      {item.subItems?.map((sub) => (
                        <button
                          key={sub.id}
                          onClick={() => onSelectTab(sub.id)}
                          className={`flex w-full items-center rounded-lg px-2 py-1.5 text-[11px] transition ${
                            activeTab === sub.id
                              ? "bg-blue-50 text-blue-700 font-bold"
                              : "text-zinc-500 hover:bg-zinc-50 hover:text-zinc-800"
                          }`}
                        >
                          {sub.label}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </div>

        {/* ANALYSIS & TOOLS */}
        <div>
          {!isCollapsed && (
            <p className="px-2 pb-1.5 text-[10px] font-bold tracking-wider text-zinc-400 uppercase">
              Analysis & Tools
            </p>
          )}
          <nav className="space-y-0.5" aria-label="Analysis and Tools">
            {analysisTools.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onSelectTab(item.id)}
                  className={`group flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium transition-all ${
                    isActive
                      ? "bg-zinc-900 text-white font-semibold"
                      : "text-zinc-600 hover:bg-zinc-100/80 hover:text-zinc-900"
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 transition-colors ${
                      isActive ? "text-blue-400" : "text-zinc-400 group-hover:text-zinc-700"
                    }`}
                  />
                  {!isCollapsed && <span>{item.label}</span>}
                </button>
              );
            })}
          </nav>
        </div>

        {/* COMMUNITY */}
        <div>
          {!isCollapsed && (
            <p className="px-2 pb-1.5 text-[10px] font-bold tracking-wider text-zinc-400 uppercase">
              Community
            </p>
          )}
          <nav className="space-y-0.5" aria-label="Community">
            {communityMenus.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onSelectTab(item.id)}
                  className={`group flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs font-medium transition-all ${
                    isActive
                      ? "bg-zinc-900 text-white font-semibold"
                      : item.isAi
                      ? "bg-blue-50/70 text-blue-900 hover:bg-blue-100/70 font-semibold"
                      : "text-zinc-600 hover:bg-zinc-100/80 hover:text-zinc-900"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    {item.isAi ? (
                      <BotLogo size="xs" animated={isActive} />
                    ) : (
                      <Icon
                        className={`h-4 w-4 transition-colors ${
                          isActive
                            ? "text-blue-400"
                            : "text-zinc-400 group-hover:text-zinc-700"
                        }`}
                      />
                    )}
                    {!isCollapsed && <span className={item.isAi ? "font-mono font-bold" : ""}>{item.label}</span>}
                  </div>

                  {!isCollapsed && item.badge && (
                    <span className="rounded-full bg-blue-600 px-1.5 py-0.5 text-[9px] font-bold text-white shadow-xs">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Mini Promotional / Membership Card like Screenshot 1 (7-days free trial / Club Card) */}
        {!isCollapsed && (
          <div className="rounded-2xl border border-lime-200 bg-lime-50/70 p-3 shadow-2xs">
            <div className="flex items-center justify-between">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-lime-400 text-lime-950">
                <Zap className="h-4 w-4 fill-current" />
              </div>
              <span className="rounded-full bg-lime-200/80 px-2 py-0.5 text-[10px] font-bold text-lime-900">
                2026 Batch
              </span>
            </div>
            <p className="mt-2 text-xs font-bold text-lime-950">GDG Campus Pass</p>
            <p className="text-[11px] text-lime-800 leading-tight mt-0.5">
              Access $200 Google Cloud credits & priority hackathon judging.
            </p>
            <button
              onClick={() => onSelectTab("chat")}
              className="mt-2.5 w-full rounded-xl bg-zinc-950 py-1.5 text-center text-xs font-bold text-white transition hover:bg-zinc-800"
            >
              Get Perks & Swag
            </button>
          </div>
        )}
      </div>

      {/* Bottom Footer & User Profile */}
      <div className="border-t border-zinc-100 p-3 space-y-1">
        <button
          onClick={() => onSelectTab("about")}
          className="flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-xs text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800"
        >
          <Settings className="h-3.5 w-3.5" />
          {!isCollapsed && <span>Settings</span>}
        </button>

        <button
          onClick={() => onSelectTab("about")}
          className="flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-xs text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800"
        >
          <HelpCircle className="h-3.5 w-3.5" />
          {!isCollapsed && <span>Help and support</span>}
        </button>

        {/* User Card */}
        <div
          onClick={onOpenProfile}
          className="flex items-center justify-between rounded-xl border border-zinc-200/70 p-2 transition hover:bg-zinc-50 cursor-pointer"
        >
          <div className="flex items-center gap-2 min-w-0">
            <div className="relative">
              <img
                src="https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150&auto=format&fit=crop&q=80"
                alt="User"
                className="h-7 w-7 rounded-full object-cover"
              />
              <span className="absolute bottom-0 right-0 h-2 w-2 rounded-full bg-emerald-500 ring-1 ring-white" />
            </div>
            {!isCollapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-zinc-800">
                  Alex Sharma
                </p>
                <p className="truncate text-[10px] text-zinc-400">
                  alex.dev@campus.edu
                </p>
              </div>
            )}
          </div>
          {!isCollapsed && <ChevronRight className="h-3.5 w-3.5 text-zinc-400" />}
        </div>
      </div>
    </aside>
  );
};
