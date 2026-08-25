import React, { useState, useRef, useEffect, useCallback } from "react";
import {
  Send,
  Paperclip,
  Mic,
  Star,
  RotateCcw,
  ChevronDown,
  User,
  ShieldCheck,
  Sparkles,
  Zap,
  HelpCircle
} from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { ApiError, sendMessage, startSession } from "../../lib/api";
import type { PendingForm, TurnResult } from "../../lib/api";
import { profileFacts } from "../../data/profile";
import { RegistrationForm } from "./RegistrationForm";
import { BotLogo } from "../common/BotLogo";
import { GDGNeuralLoader } from "../common/GDGNeuralLoader";
import { StreamingBotMessage } from "./StreamingBotMessage";

interface DevBotInterfaceProps {
  initialPrompt?: string;
  onClearInitialPrompt?: () => void;
}

interface Message {
  id: string;
  sender: "user" | "bot";
  text: string;
  turn?: TurnResult;
  timestamp: string;
}

export const DevBotInterface: React.FC<DevBotInterfaceProps> = ({
  initialPrompt,
  onClearInitialPrompt,
}) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [model, setModel] = useState("<DevNexus /> 2.5 Flash");
  const [showModelDropdown, setShowModelDropdown] = useState(false);
  const [isFavorited, setIsFavorited] = useState(false);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [form, setForm] = useState<PendingForm | null>(null);
  const [facts, setFacts] = useState<Record<string, string>>({});

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const handleSend = useCallback(async (textToSend?: string) => {
    const query = (textToSend || input).trim();
    if (!query || loading) return;

    const userMsg: Message = {
      id: `usr_${Date.now()}`,
      sender: "user",
      text: query,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      let sessionId = activeSessionId;
      if (!sessionId) {
        const opened = await startSession(profileFacts());
        sessionId = opened.session_id;
        setActiveSessionId(sessionId);
        setFacts(opened.facts);
      }

      const turn: TurnResult = await sendMessage(query, sessionId);
      setActiveSessionId(turn.session_id);

      if (turn.action_state === "cancelled") {
        setForm(null);
      } else if (turn.action_fields.length > 0 && turn.action_name) {
        setForm({
          session_id: turn.session_id,
          action_name: turn.action_name,
          action_title: turn.action_title ?? "Form",
          state: turn.action_state ?? "collecting",
          fields: turn.action_fields,
          complete: turn.action_fields.every((f) => !f.required || f.filled),
        });
      }

      const botMsg: Message = {
        id: `bot_${Date.now()}`,
        sender: "bot",
        text: turn.answer,
        turn: turn,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      setMessages((prev) => [...prev, botMsg]);
    } catch (caught) {
      const errorMsg: Message = {
        id: `err_${Date.now()}`,
        sender: "bot",
        text:
          caught instanceof ApiError
            ? caught.message
            : "I could not reach the assistant. Is the backend running on port 8010?",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  }, [input, loading, activeSessionId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    if (initialPrompt && initialPrompt.trim().length > 0) {
      void handleSend(initialPrompt);
      if (onClearInitialPrompt) onClearInitialPrompt();
    }
  }, [initialPrompt, handleSend, onClearInitialPrompt]);

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleNewChat = () => {
    setMessages([]);
    setActiveSessionId(null);
    setForm(null);
    setFacts({});
  };

  return (
    <div className="flex h-[calc(100vh-4rem)] w-full overflow-hidden bg-white">
      <div className="flex min-w-0 flex-1 flex-col justify-between">
        {/* Top Header */}
        <header className="flex h-14 w-full shrink-0 items-center justify-between border-b border-zinc-200/80 bg-white/95 px-4 md:px-8 backdrop-blur-xs z-10">
          {/* Left: Bot Status & Model Selector */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2.5">
              <div className="relative flex h-8 w-8 items-center justify-center rounded-xl bg-zinc-950 border border-zinc-800 shadow-sm">
                <BotLogo size="xs" animated={true} />
              </div>

              <div className="flex flex-col">
                <div className="flex items-center gap-1.5">
                  <span className="font-mono text-xs font-bold text-zinc-900 tracking-tight">
                    &lt;DevNexus /&gt;
                  </span>
                  <span className="rounded-full bg-blue-50 border border-blue-200/80 px-2 py-0.2 text-[9px] font-bold font-mono text-blue-700">
                    GDG Brain 2.5
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span className="text-[10px] text-zinc-500 font-medium font-sans">
                    Grounded Chapter Engine • Online
                  </span>
                </div>
              </div>
            </div>

            <div className="h-4 w-[1px] bg-zinc-200 hidden sm:block" />

            {/* Model Selector Dropdown */}
            <div className="relative hidden sm:block">
              <button
                onClick={() => setShowModelDropdown(!showModelDropdown)}
                className="flex items-center gap-2 rounded-xl border border-zinc-200 bg-zinc-50/90 px-3 py-1 text-xs font-bold font-mono text-zinc-800 hover:bg-zinc-100 transition shadow-2xs"
              >
                <BotLogo size="xs" />
                <span>{model}</span>
                <ChevronDown className="h-3 w-3 text-zinc-400" />
              </button>

              <AnimatePresence>
                {showModelDropdown && (
                  <motion.div
                    initial={{ opacity: 0, y: -4, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -4, scale: 0.95 }}
                    transition={{ duration: 0.15 }}
                    className="absolute left-0 mt-1 w-56 rounded-xl border border-zinc-200 bg-white p-1.5 shadow-lg z-50"
                  >
                    {[
                      "<DevNexus /> 2.5 Flash",
                      "Gemini 2.5 Pro (GDG Brain)",
                      "Claude 3.7 Sonnet (Kernel)",
                      "DeepSeek Code R1",
                    ].map((m) => (
                      <button
                        key={m}
                        onClick={() => {
                          setModel(m);
                          setShowModelDropdown(false);
                        }}
                        className={`w-full text-left px-3 py-1.5 text-xs font-mono rounded-lg transition ${
                          model === m ? "bg-blue-50 text-blue-700 font-bold" : "text-zinc-700 hover:bg-zinc-50"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>

          {/* Right: Quick Action Controls */}
          <div className="flex items-center gap-2">
            <button
              onClick={handleNewChat}
              className="flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50 hover:text-zinc-900 transition shadow-2xs active:scale-95"
              title="Start new conversation"
            >
              <RotateCcw className="h-3.5 w-3.5 text-zinc-500" />
              <span className="hidden sm:inline">New Chat</span>
            </button>

            <button
              onClick={() => setIsFavorited(!isFavorited)}
              className={`flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition shadow-2xs active:scale-95 ${
                isFavorited
                  ? "bg-amber-50 border-amber-200 text-amber-700"
                  : "border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
              }`}
            >
              <Star
                className={`h-3.5 w-3.5 ${
                  isFavorited ? "fill-amber-500 text-amber-500" : "text-zinc-400"
                }`}
              />
              <span className="hidden md:inline">{isFavorited ? "Favorited" : "Favorite"}</span>
            </button>
          </div>
        </header>

        {/* Main Conversation Stream */}
        <div className="flex-1 overflow-y-auto p-4 md:p-8 space-y-6">
          {messages.length === 0 ? (
            /* Welcome Hero Greeting with Staggered Motion */
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
              className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center text-center py-8"
            >
              <motion.div
                whileHover={{ scale: 1.05 }}
                className="relative flex h-16 w-16 items-center justify-center rounded-3xl bg-zinc-950 text-white shadow-xl border border-zinc-800 overflow-hidden"
              >
                <div className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/20 to-transparent animate-shine-sweep" />
                <BotLogo size="lg" animated={true} />
              </motion.div>

              <h2 className="mt-5 text-2xl font-extrabold text-zinc-900 md:text-3xl font-mono tracking-tight">
                Hi there! Welcome to <span className="google-gradient-text">&lt;DevNexus /&gt;</span>
              </h2>
              <p className="mt-2 text-xs text-zinc-500 md:text-sm max-w-lg">
                Official developer AI assistant for GDG On Campus (150+ members). Ask anything about recruitment, domain tracks, hackathons, cloud perks & club policies!
              </p>

              {/* Quick Starter Cards with Staggered Animation */}
              <div className="mt-8 grid w-full grid-cols-1 gap-3.5 sm:grid-cols-3">
                {/* Card 1: Recruitment */}
                <motion.button
                  whileHover={{ y: -3, scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() =>
                    handleSend(
                      "What is the recruitment process, eligibility, and window for joining GDG On Campus?"
                    )
                  }
                  className="group flex flex-col items-start rounded-2xl border border-zinc-200 bg-white p-4 text-left shadow-2xs transition hover:border-blue-300 hover:shadow-md"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600 group-hover:scale-110 transition-transform">
                    <BotLogo size="xs" />
                  </div>
                  <h3 className="mt-3 text-xs font-bold text-zinc-900 group-hover:text-blue-600 transition">
                    Recruitment (Sept 1–15)
                  </h3>
                  <p className="mt-1 text-[11px] text-zinc-500 leading-snug">
                    5-step roadmap, 1st–3rd year eligibility & application form.
                  </p>
                </motion.button>

                {/* Card 2: Leadership & Teams */}
                <motion.button
                  whileHover={{ y: -3, scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() =>
                    handleSend(
                      "Who are the chapter leaders (President, VP, Tech Head) and domain leads?"
                    )
                  }
                  className="group flex flex-col items-start rounded-2xl border border-zinc-200 bg-white p-4 text-left shadow-2xs transition hover:border-amber-300 hover:shadow-md"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600 group-hover:scale-110 transition-transform">
                    <User className="h-4 w-4" />
                  </div>
                  <h3 className="mt-3 text-xs font-bold text-zinc-900 group-hover:text-amber-600 transition">
                    Leads & Domain Teams
                  </h3>
                  <p className="mt-1 text-[11px] text-zinc-500 leading-snug">
                    Aditya Kumar, Meera Joshi, Rohan Desai & 6 technical track leads.
                  </p>
                </motion.button>

                {/* Card 3: Rules & Policy */}
                <motion.button
                  whileHover={{ y: -3, scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() =>
                    handleSend(
                      "What are the club rules to stay active and the team switching policy?"
                    )
                  }
                  className="group flex flex-col items-start rounded-2xl border border-zinc-200 bg-white p-4 text-left shadow-2xs transition hover:border-emerald-300 hover:shadow-md"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 group-hover:scale-110 transition-transform">
                    <ShieldCheck className="h-4 w-4" />
                  </div>
                  <h3 className="mt-3 text-xs font-bold text-zinc-900 group-hover:text-emerald-600 transition">
                    Club Rules & Policy
                  </h3>
                  <p className="mt-1 text-[11px] text-zinc-500 leading-snug">
                    2 events/month active rule, alumni transition, & project mandate.
                  </p>
                </motion.button>
              </div>

              {/* Suggestions chips row */}
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                <span className="text-[11px] text-zinc-400 flex items-center gap-1">
                  <Zap className="h-3 w-3 text-amber-500" />
                  Try asking:
                </span>
                {[
                  "How to earn GCP Cloud Badges?",
                  "Google Solution Challenge 2026",
                  "What skills do I need for AI/ML track?",
                ].map((sug, i) => (
                  <button
                    key={i}
                    onClick={() => handleSend(sug)}
                    className="rounded-full border border-zinc-200/80 bg-zinc-50 px-3 py-1 text-[11px] font-medium text-zinc-600 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 transition"
                  >
                    {sug}
                  </button>
                ))}
              </div>
            </motion.div>
          ) : (
            /* Conversation Stream */
            <div className="mx-auto max-w-4xl space-y-6">
              {messages.map((msg, index) => {
                const isLatest = index === messages.length - 1;
                if (msg.sender === "bot") {
                  return (
                    <StreamingBotMessage
                      key={msg.id}
                      id={msg.id}
                      text={msg.text}
                      turn={msg.turn}
                      timestamp={msg.timestamp}
                      isLatest={isLatest}
                      onSendFollowUp={(prompt) => void handleSend(prompt)}
                      onCopy={handleCopy}
                      isCopied={copiedId === msg.id}
                    />
                  );
                }

                // User message
                return (
                  <motion.div
                    key={msg.id}
                    initial={{ opacity: 0, y: 10, scale: 0.98 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    transition={{ duration: 0.2 }}
                    className="flex justify-end gap-3.5"
                  >
                    <div className="max-w-[85%] md:max-w-[75%] rounded-2xl p-4 text-xs leading-relaxed bg-zinc-900 text-white rounded-br-xs shadow-xs">
                      <p className="whitespace-pre-wrap">{msg.text}</p>
                    </div>
                  </motion.div>
                );
              })}

              {/* GDG-Linked Neural Loading Animation */}
              {loading && (
                <motion.div
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex justify-start"
                >
                  <GDGNeuralLoader size="md" className="max-w-md" />
                </motion.div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Bottom Input Area */}
        <footer className="border-t border-zinc-100 bg-white p-4 md:px-8">
          <div className="mx-auto max-w-4xl space-y-2">
            {/* Input pill box */}
            <div className="flex items-center gap-2 rounded-2xl border border-zinc-200 bg-zinc-50/70 p-1.5 shadow-2xs focus-within:border-blue-500 focus-within:bg-white focus-within:ring-2 focus-within:ring-blue-100 transition">
              <button
                type="button"
                className="rounded-xl p-2 text-zinc-400 hover:bg-zinc-200/60 hover:text-zinc-700 transition"
                title="Attach file"
              >
                <Paperclip className="h-4 w-4" />
              </button>

              <button
                type="button"
                className="flex items-center gap-1 rounded-xl px-2 py-1 text-xs font-semibold text-zinc-600 hover:bg-zinc-200/60 transition"
                title="Voice input"
              >
                <Mic className="h-4 w-4 text-zinc-500" />
                <span className="hidden sm:inline text-[11px]">Voice</span>
              </button>

              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
                placeholder="Ask <DevNexus /> anything about GDG On Campus, events, or code..."
                className="flex-1 bg-transparent px-2 py-1.5 text-xs text-zinc-900 placeholder-zinc-400 focus:outline-none"
              />

              <motion.button
                whileTap={{ scale: 0.92 }}
                onClick={() => void handleSend()}
                disabled={!input.trim() || loading}
                className="flex items-center gap-1.5 rounded-xl bg-zinc-950 px-4 py-2 text-xs font-bold text-white shadow transition hover:bg-zinc-800 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <span>Send</span>
                <Send className="h-3.5 w-3.5" />
              </motion.button>
            </div>

            <p className="text-center text-[10px] text-zinc-400">
              ⓘ Grounded in verified GDG On Campus Handbook, Recruitment Pipeline & Events Calendar.
            </p>
          </div>
        </footer>
      </div>

      {form && activeSessionId && (
        <RegistrationForm
          sessionId={activeSessionId}
          form={form}
          facts={facts}
          onChanged={setForm}
          onCancelled={() => setForm(null)}
        />
      )}
    </div>
  );
};
