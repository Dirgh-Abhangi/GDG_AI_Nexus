import React, { useState } from "react";
import {
  Search,
  SlidersHorizontal,
  ChevronDown,
  X,
  CheckCircle2,
  Code
} from "lucide-react";
import { NotableMovers } from "./NotableMovers";
import { LeaderboardTable } from "./LeaderboardTable";
import { KeyEventsWidget } from "./KeyEventsWidget";
import { AchievementsWidget } from "./AchievementsWidget";
import type {
  GDGEvent,
  NotableMover,
  LeaderboardListing,
  GDGAchievement
} from "../../data/gdgData";
import confetti from "canvas-confetti";
import { BotLogo } from "../common/BotLogo";

interface MainDashboardProps {
  onOpenChatWithPrompt?: (prompt: string) => void;
  onNavigateToSection?: (section: string) => void;
}

export const MainDashboard: React.FC<MainDashboardProps> = ({
  onOpenChatWithPrompt,
}) => {
  const [selectedMover, setSelectedMover] = useState<NotableMover | null>(null);
  const [selectedListing, setSelectedListing] = useState<LeaderboardListing | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<GDGEvent | null>(null);
  const [selectedAchievement, setSelectedAchievement] = useState<GDGAchievement | null>(null);
  const [rsvpSuccess, setRsvpSuccess] = useState<string | null>(null);

  const [filterCategory, setFilterCategory] = useState("Hackathons");
  const [filterTrack, setFilterTrack] = useState("All Tracks");
  const [heroSearch, setHeroSearch] = useState("");

  const handleRsvp = (event: GDGEvent) => {
    confetti({
      particleCount: 100,
      spread: 70,
      origin: { y: 0.6 },
      colors: ["#4285F4", "#EA4335", "#FBBC05", "#34A853"],
    });
    setRsvpSuccess(`Successfully registered for ${event.title}! Verification sent to student email.`);
    setTimeout(() => setRsvpSuccess(null), 5000);
  };

  return (
    <div className="space-y-6 pb-12">
      {/* RSVP Notification toast */}
      {rsvpSuccess && (
        <div className="fixed bottom-6 right-6 z-50 flex items-center gap-3 rounded-2xl bg-zinc-950 px-4 py-3 text-xs font-semibold text-white shadow-2xl animate-in slide-in-from-bottom-4">
          <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
          <span>{rsvpSuccess}</span>
          <button
            onClick={() => setRsvpSuccess(null)}
            className="ml-2 text-zinc-400 hover:text-white"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Hero Section matching Screenshot 1 */}
      <div className="flex flex-col gap-4">
        {/* Category Pill Tag */}
        <div>
          <span className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-600 shadow-2xs">
            Hackathon & Contest Markets
          </span>
        </div>

        {/* Main Title & Search Bar Row */}
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div className="max-w-2xl">
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900 md:text-3xl lg:text-4xl leading-tight">
              Explore club and hackathon-backed squads across the{" "}
              <span className="google-gradient-text">2026 season</span>
            </h1>
          </div>

          {/* Search bar + Season Dropdown */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="text"
                placeholder="Search squad or track name"
                value={heroSearch}
                onChange={(e) => setHeroSearch(e.target.value)}
                className="w-56 rounded-xl border border-zinc-200 bg-white pl-9 pr-3 py-2 text-xs text-zinc-900 shadow-2xs placeholder-zinc-400 focus:border-blue-500 focus:outline-none sm:w-64"
              />
            </div>

            <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-700 shadow-2xs flex items-center gap-2">
              <span>Season 2025/26</span>
              <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
            </div>
          </div>
        </div>

        {/* Filter Pills row: Hackathons / CP, Tracks, Filter button */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-200/80 pb-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold text-zinc-700">Category Listings</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Category selector */}
            <div className="relative">
              <select
                value={filterCategory}
                onChange={(e) => setFilterCategory(e.target.value)}
                className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 shadow-2xs focus:border-blue-400 focus:outline-none"
              >
                <option value="Hackathons">🏆 Hackathons</option>
                <option value="CP Contests">💻 CP Contests</option>
                <option value="Solution Challenge">🌍 Solution Challenge</option>
              </select>
            </div>

            {/* Track selector */}
            <div className="relative">
              <select
                value={filterTrack}
                onChange={(e) => setFilterTrack(e.target.value)}
                className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 shadow-2xs focus:border-blue-400 focus:outline-none"
              >
                <option value="All Tracks">🌐 All Tracks</option>
                <option value="AI">🤖 AI & Machine Learning</option>
                <option value="Web">🕸️ Web Development</option>
                <option value="Cloud">☁️ Cloud & DevOps</option>
                <option value="Mobile">📱 Mobile & Flutter</option>
              </select>
            </div>

            <button
              onClick={() => {
                setFilterCategory("Hackathons");
                setFilterTrack("All Tracks");
                setHeroSearch("");
              }}
              className="flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 shadow-2xs hover:bg-zinc-50"
            >
              <SlidersHorizontal className="h-3.5 w-3.5 text-zinc-400" />
              <span>Reset Filter</span>
            </button>
          </div>
        </div>
      </div>

      {/* Main Two-Column Layout matching Screenshot 1 */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left 8 Columns: Notable Movers & Listings Table */}
        <div className="space-y-6 xl:col-span-8">
          {/* Notable Movers Carousel / Cards */}
          <NotableMovers onSelectMover={(mover) => setSelectedMover(mover)} />

          {/* Main Listings Table */}
          <LeaderboardTable onSelectItem={(item) => setSelectedListing(item)} />
        </div>

        {/* Right 4 Columns: Key Dates & Upcoming Events + Latest News */}
        <div className="space-y-6 xl:col-span-4">
          <KeyEventsWidget
            onSelectEvent={(evt) => setSelectedEvent(evt)}
            onQuickRsvp={handleRsvp}
          />

          <AchievementsWidget
            onSelectAchievement={(ach) => setSelectedAchievement(ach)}
          />
        </div>
      </div>

      {/* MODAL: Mover Team Detail Modal */}
      {selectedMover && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <img
                  src={selectedMover.avatar}
                  alt={selectedMover.name}
                  className="h-12 w-12 rounded-2xl object-cover ring-1 ring-zinc-200"
                />
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-bold text-zinc-900">
                      {selectedMover.name}
                    </h2>
                    <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700">
                      Rank #{selectedMover.rank}
                    </span>
                  </div>
                  <p className="text-xs text-zinc-500">{selectedMover.track}</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedMover(null)}
                className="rounded-full p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3">
              <div className="rounded-xl bg-zinc-50 p-3 text-xs text-zinc-700 leading-relaxed">
                {selectedMover.description}
              </div>

              <div className="grid grid-cols-3 gap-2 rounded-xl border border-zinc-100 p-3 text-center">
                <div>
                  <span className="text-[10px] text-zinc-400">Total Points</span>
                  <p className="font-mono text-sm font-bold text-zinc-900">
                    {selectedMover.points.toLocaleString()}
                  </p>
                </div>
                <div>
                  <span className="text-[10px] text-zinc-400">Score Rating</span>
                  <p className="font-mono text-sm font-bold text-blue-600">
                    {selectedMover.valuationValue}
                  </p>
                </div>
                <div>
                  <span className="text-[10px] text-zinc-400">Team Size</span>
                  <p className="font-mono text-sm font-bold text-zinc-900">
                    {selectedMover.membersCount} Members
                  </p>
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-zinc-100 pt-3">
                <div className="flex items-center gap-2">
                  <img
                    src={selectedMover.leadAvatar}
                    alt={selectedMover.leadMember}
                    className="h-6 w-6 rounded-full object-cover"
                  />
                  <span className="text-xs font-semibold text-zinc-700">
                    Team Lead: {selectedMover.leadMember}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => {
                      if (onOpenChatWithPrompt) {
                        onOpenChatWithPrompt(`Tell me more about team ${selectedMover.name} and their project ${selectedMover.topProject}`);
                      }
                      setSelectedMover(null);
                    }}
                    className="flex items-center gap-1.5 rounded-xl bg-blue-50 px-3 py-1.5 text-xs font-bold text-blue-700 hover:bg-blue-100 transition"
                  >
                    <BotLogo size="xs" />
                    <span>Ask &lt;DevNexus /&gt;</span>
                  </button>

                  <a
                    href={selectedMover.repoUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 rounded-xl bg-zinc-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
                  >
                    <Code className="h-3.5 w-3.5" />
                    <span>Repo</span>
                  </a>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Event Detail Modal */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-start justify-between">
              <div>
                <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700">
                  {selectedEvent.category} • {selectedEvent.track}
                </span>
                <h2 className="mt-1 text-lg font-bold text-zinc-900">
                  {selectedEvent.title}
                </h2>
              </div>
              <button
                onClick={() => setSelectedEvent(null)}
                className="rounded-full p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <p className="mt-3 text-xs text-zinc-600 leading-relaxed">
              {selectedEvent.description}
            </p>

            <div className="mt-4 space-y-2 rounded-xl bg-zinc-50 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-zinc-500">Date & Time</span>
                <span className="font-semibold text-zinc-800">
                  {selectedEvent.date} • {selectedEvent.time}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-zinc-500">Location / Platform</span>
                <span className="font-semibold text-zinc-800">
                  {selectedEvent.location}
                </span>
              </div>
              {selectedEvent.prizes && (
                <div className="flex items-center justify-between">
                  <span className="text-zinc-500">Prizes & Perks</span>
                  <span className="font-bold text-emerald-600">
                    {selectedEvent.prizes}
                  </span>
                </div>
              )}
            </div>

            {selectedEvent.speakers && (
              <div className="mt-4">
                <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-400">
                  Featured Speakers & Mentors
                </span>
                <div className="mt-2 flex flex-wrap gap-2">
                  {selectedEvent.speakers.map((sp, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 rounded-xl border border-zinc-200 bg-white p-1.5 pr-3 shadow-2xs"
                    >
                      <img
                        src={sp.avatar}
                        alt={sp.name}
                        className="h-6 w-6 rounded-full object-cover"
                      />
                      <div>
                        <p className="text-xs font-bold text-zinc-800">{sp.name}</p>
                        <p className="text-[10px] text-zinc-500">{sp.role}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="mt-6 flex items-center justify-end gap-2 border-t border-zinc-100 pt-4">
              <button
                onClick={() => setSelectedEvent(null)}
                className="rounded-xl border border-zinc-200 px-4 py-2 text-xs font-semibold text-zinc-600 hover:bg-zinc-50"
              >
                Close
              </button>
              <button
                onClick={() => {
                  handleRsvp(selectedEvent);
                  setSelectedEvent(null);
                }}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white shadow hover:bg-blue-700"
              >
                Confirm RSVP & Claim Badge
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Leaderboard Item Inspection */}
      {selectedListing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <img
                  src={selectedListing.avatar}
                  alt={selectedListing.name}
                  className="h-12 w-12 rounded-2xl object-cover ring-1 ring-zinc-200"
                />
                <div>
                  <h2 className="text-lg font-bold text-zinc-900">
                    {selectedListing.name}
                  </h2>
                  <p className="text-xs text-zinc-500">{selectedListing.track}</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedListing(null)}
                className="rounded-full p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3">
              <p className="rounded-xl bg-zinc-50 p-3 text-xs text-zinc-700 leading-relaxed">
                {selectedListing.details}
              </p>

              {selectedListing.techStack && (
                <div>
                  <span className="text-[11px] font-semibold text-zinc-500">Tech Stack & Tags:</span>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {selectedListing.techStack.map((tech, i) => (
                      <span key={i} className="rounded-lg bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700">
                        {tech}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {selectedListing.members && (
                <div className="border-t border-zinc-100 pt-2.5">
                  <span className="text-[11px] font-semibold text-zinc-500">Team Roster:</span>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {selectedListing.members.map((m, i) => (
                      <span key={i} className="rounded-lg bg-zinc-100 px-2 py-0.5 text-[10px] font-medium text-zinc-700">
                        {m}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 border-t border-zinc-100 pt-3">
                <button
                  onClick={() => setSelectedListing(null)}
                  className="rounded-xl border border-zinc-200 px-4 py-1.5 text-xs font-semibold text-zinc-600 hover:bg-zinc-50"
                >
                  Close
                </button>
                {selectedListing.githubUrl && (
                  <a
                    href={selectedListing.githubUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 rounded-xl bg-zinc-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
                  >
                    <Code className="h-3.5 w-3.5" />
                    <span>View Project</span>
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Achievement News Detail */}
      {selectedAchievement && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-start justify-between">
              <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700">
                {selectedAchievement.source} • {selectedAchievement.timeAgo}
              </span>
              <button
                onClick={() => setSelectedAchievement(null)}
                className="rounded-full p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <h2 className="mt-2 text-base font-bold text-zinc-900 leading-snug">
              {selectedAchievement.title}
            </h2>

            <img
              src={selectedAchievement.image}
              alt={selectedAchievement.title}
              className="mt-3 h-48 w-full rounded-xl object-cover ring-1 ring-zinc-200"
            />

            <p className="mt-3 text-xs text-zinc-600 leading-relaxed">
              {selectedAchievement.summary}
            </p>

            <div className="mt-5 flex justify-end">
              <button
                onClick={() => setSelectedAchievement(null)}
                className="rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
