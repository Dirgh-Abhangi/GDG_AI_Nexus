import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { TopBanner } from "./components/layout/TopBanner";
import { Sidebar } from "./components/layout/Sidebar";
import { Navbar } from "./components/layout/Navbar";
import { MainDashboard } from "./components/dashboard/MainDashboard";
import { DevBotInterface } from "./components/chat/DevBotInterface";
import { TeamDirectory } from "./components/team/TeamDirectory";
import { EventsCalendar } from "./components/events/EventsCalendar";
import { AboutChapter } from "./components/about/AboutChapter";
import { ProjectsShowcase } from "./components/showcase/ProjectsShowcase";
import { TechTracksView } from "./components/tracks/TechTracksView";
import { SearchModal } from "./components/modals/SearchModal";
import { ProfileModal } from "./components/modals/ProfileModal";
import { BotLogo } from "./components/common/BotLogo";

export default function App() {
  const [activeTab, setActiveTab] = useState<string>("home");
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [initialBotPrompt, setInitialBotPrompt] = useState<string>("");

  const handleOpenChatWithPrompt = (prompt: string) => {
    setInitialBotPrompt(prompt);
    setActiveTab("chat");
  };

  const handleSelectSearchAction = (type: string, payload?: any) => {
    if (type === "open_search") {
      setIsSearchOpen(true);
    } else if (type === "chat_prompt") {
      handleOpenChatWithPrompt(payload);
    } else if (type === "view_event") {
      setActiveTab("events");
    } else if (type === "view_team") {
      setActiveTab("team");
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#F8F9FA] text-zinc-900 antialiased font-sans selection:bg-blue-100 selection:text-blue-900">
      {/* Top Countdown Banner */}
      <TopBanner onRegisterClick={() => setActiveTab("events")} />

      {/* Main Layout Container */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left GDG Sidebar */}
        <Sidebar
          activeTab={activeTab}
          onSelectTab={(tab) => {
            if (tab.startsWith("hackathons")) {
              setActiveTab("home");
            } else {
              setActiveTab(tab);
            }
          }}
          onOpenSearch={() => setIsSearchOpen(true)}
          onOpenProfile={() => setIsProfileOpen(true)}
          isCollapsed={isSidebarCollapsed}
          onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
        />

        {/* Right Main Content Area */}
        <div className="flex flex-1 flex-col overflow-y-auto min-w-0">
          {/* Top Navigation Bar */}
          <Navbar
            currentSection={activeTab}
            onOpenChat={() => setActiveTab("chat")}
            onOpenSearch={() => setIsSearchOpen(true)}
            onOpenProfile={() => setIsProfileOpen(true)}
            onNavigate={(sec) => setActiveTab(sec)}
          />

          {/* Active View Router with Fluid Motion */}
          <main
            className={`flex-1 w-full ${
              activeTab === "chat"
                ? "h-[calc(100vh-4rem)] p-0 overflow-hidden"
                : "px-4 py-6 md:px-8 max-w-7xl mx-auto"
            }`}
          >
            <AnimatePresence mode="wait">
              {activeTab === "home" && (
                <motion.div
                  key="home"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <MainDashboard
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                    onNavigateToSection={(sec) => setActiveTab(sec)}
                  />
                </motion.div>
              )}

              {activeTab === "chat" && (
                <motion.div
                  key="chat"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.15 }}
                  className="h-full w-full"
                >
                  <DevBotInterface
                    initialPrompt={initialBotPrompt}
                    onClearInitialPrompt={() => setInitialBotPrompt("")}
                  />
                </motion.div>
              )}

              {activeTab === "team" && (
                <motion.div
                  key="team"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <TeamDirectory
                    onAskAboutMember={(name) =>
                      handleOpenChatWithPrompt(`Tell me more about ${name}'s leadership role in the GDG team and how to collaborate with them.`)
                    }
                  />
                </motion.div>
              )}

              {activeTab === "events" && (
                <motion.div
                  key="events"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <EventsCalendar
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                  />
                </motion.div>
              )}

              {activeTab === "about" && (
                <motion.div
                  key="about"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <AboutChapter
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                  />
                </motion.div>
              )}

              {activeTab === "tracks" && (
                <motion.div
                  key="tracks"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <TechTracksView
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                  />
                </motion.div>
              )}

              {activeTab === "showcase" && (
                <motion.div
                  key="showcase"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <ProjectsShowcase
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                  />
                </motion.div>
              )}

              {activeTab === "achievements" && (
                <motion.div
                  key="achievements"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <AboutChapter
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                  />
                </motion.div>
              )}

              {(activeTab === "roadmaps" || activeTab === "news") && (
                <motion.div
                  key="misc"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  <MainDashboard
                    onOpenChatWithPrompt={handleOpenChatWithPrompt}
                    onNavigateToSection={(sec) => setActiveTab(sec)}
                  />
                </motion.div>
              )}
            </AnimatePresence>
          </main>
        </div>
      </div>

      {/* Floating Quick Action Button for <DevNexus /> */}
      {activeTab !== "chat" && (
        <motion.button
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          whileHover={{ scale: 1.06, y: -2 }}
          whileTap={{ scale: 0.95 }}
          onClick={() => setActiveTab("chat")}
          className="group fixed bottom-6 right-6 z-40 flex items-center gap-2.5 overflow-hidden rounded-full bg-zinc-950 px-4 py-2.5 text-xs font-bold text-white shadow-2xl border border-zinc-700/70 backdrop-blur-md transition-all duration-300 hover:border-blue-500/80 hover:shadow-[0_0_25px_-2px_rgba(66,133,244,0.45)]"
          title="Open <DevNexus /> AI"
        >
          {/* Animated light sweep */}
          <div className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/20 to-transparent animate-shine-sweep" />

          {/* Bot Logo with pulsing glow */}
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-zinc-900 border border-zinc-700/60 shadow-inner group-hover:border-blue-500/50 transition-colors">
            <BotLogo size="xs" animated={true} />
          </div>

          <div className="flex flex-col items-start text-left">
            <div className="flex items-center gap-1.5 leading-none">
              <span className="font-mono text-xs font-bold text-zinc-100 group-hover:text-white tracking-tight">
                &lt;DevNexus /&gt;
              </span>
              <span className="flex h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
            </div>
            <span className="text-[9px] font-medium text-zinc-400 font-mono mt-0.5">
              Ask Chapter Bot
            </span>
          </div>

          {/* Version Chip */}
          <span className="ml-1 rounded-full bg-blue-500/20 border border-blue-500/30 px-2 py-0.5 text-[9px] font-mono font-bold text-blue-300 shadow-xs">
            v2.5
          </span>
        </motion.button>
      )}

      {/* Global Search Modal */}
      <SearchModal
        isOpen={isSearchOpen}
        onClose={() => setIsSearchOpen(false)}
        onSelectAction={handleSelectSearchAction}
      />

      {/* Student Profile Drawer */}
      <ProfileModal
        isOpen={isProfileOpen}
        onClose={() => setIsProfileOpen(false)}
        onOpenChatWithPrompt={handleOpenChatWithPrompt}
      />
    </div>
  );
}
