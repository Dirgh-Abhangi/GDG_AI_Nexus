import React, { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Copy, Check, FastForward, Sparkles } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import type { TurnResult } from "../../lib/api";
import { BotLogo } from "../common/BotLogo";

interface StreamingBotMessageProps {
  id: string;
  text: string;
  turn?: TurnResult;
  timestamp: string;
  isLatest: boolean;
  onSendFollowUp: (prompt: string) => void;
  onCopy: (id: string, text: string) => void;
  isCopied: boolean;
}

export const StreamingBotMessage: React.FC<StreamingBotMessageProps> = ({
  id,
  text,
  turn,
  isLatest,
  onSendFollowUp,
  onCopy,
  isCopied,
}) => {
  // Only stream if it's the newest message and hasn't been completed yet
  const [displayedLength, setDisplayedLength] = useState<number>(isLatest ? 0 : text.length);
  const [isStreaming, setIsStreaming] = useState<boolean>(isLatest && text.length > 0);
  const [actionFormSubmitted, setActionFormSubmitted] = useState(false);
  const animFrameRef = useRef<number | null>(null);

  useEffect(() => {
    if (!isLatest) {
      setDisplayedLength(text.length);
      setIsStreaming(false);
      return;
    }

    setDisplayedLength(0);
    setIsStreaming(true);

    let currentIndex = 0;
    const totalLength = text.length;
    // Dynamic speed: faster for very long answers, crisp for normal answers
    const charsPerStep = totalLength > 600 ? 5 : totalLength > 300 ? 3 : 2;
    const intervalMs = 18;

    const interval = setInterval(() => {
      currentIndex = Math.min(currentIndex + charsPerStep, totalLength);
      setDisplayedLength(currentIndex);

      if (currentIndex >= totalLength) {
        clearInterval(interval);
        setIsStreaming(false);
      }
    }, intervalMs);

    return () => {
      clearInterval(interval);
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, [text, isLatest]);

  const handleSkip = () => {
    setDisplayedLength(text.length);
    setIsStreaming(false);
  };

  const displayedText = text.slice(0, displayedLength);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.25, ease: "easeOut" }}
      className="flex gap-3.5 justify-start"
    >
      {/* High-tech Obsidian Bot Avatar */}
      <div className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-zinc-950 border border-zinc-800 text-white shadow-xs">
        <BotLogo size="xs" animated={isStreaming} />
        {isStreaming && (
          <span className="absolute -top-1 -right-1 flex h-2.5 w-2.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-blue-500"></span>
          </span>
        )}
      </div>

      <div className="max-w-[88%] md:max-w-[80%] rounded-2xl p-4 text-xs leading-relaxed bg-white border border-zinc-200/90 text-zinc-800 rounded-bl-xs shadow-2xs">
        {/* Streaming Live Header Banner */}
        {isStreaming && (
          <div className="mb-2.5 flex items-center justify-between border-b border-blue-100 bg-blue-50/50 -mx-4 -mt-4 px-4 py-1.5 rounded-t-2xl">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-blue-700">
              <Sparkles className="h-3 w-3 animate-spin text-blue-600" />
              <span>&lt;DevNexus /&gt; is generating response...</span>
            </div>
            <button
              onClick={handleSkip}
              className="flex items-center gap-1 rounded-md bg-white px-2 py-0.5 text-[10px] font-bold text-zinc-600 shadow-2xs hover:bg-blue-600 hover:text-white transition"
              title="Skip animation"
            >
              <FastForward className="h-2.5 w-2.5" />
              <span>Skip</span>
            </button>
          </div>
        )}

        {/* Formatted Markdown Body */}
        <div className="prose prose-xs max-w-none text-zinc-800 leading-relaxed font-sans">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {displayedText}
          </ReactMarkdown>

          {/* Glowing Animated Typewriter Cursor */}
          {isStreaming && (
            <span className="inline-block ml-1 h-3.5 w-1.5 rounded-xs bg-blue-600 animate-pulse-live align-middle" />
          )}
        </div>

        {/* Post-generation Interactive Elements (rendered when stream finishes or nearly finishes) */}
        {!isStreaming && (
          <AnimatePresence>
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3 }}
              className="space-y-3 mt-3 pt-2 border-t border-zinc-100"
            >
              {/* Interactive Form Action */}
              {turn?.action_fields && turn.action_fields.length > 0 && !actionFormSubmitted && (
                <div className="rounded-xl border border-blue-200 bg-gradient-to-br from-blue-50/80 to-indigo-50/40 p-3.5 shadow-2xs">
                  <div className="flex items-center gap-2 text-blue-900 font-bold text-xs">
                    <BotLogo size="xs" />
                    <span>{turn.action_title || "Action Form"}</span>
                  </div>
                  <div className="mt-2.5 space-y-2">
                    {turn.action_fields.map((f, i) => (
                      <div key={i} className="flex flex-col gap-1">
                        <label className="text-[10px] font-semibold text-zinc-600">
                          {f.label} {f.required && <span className="text-red-500">*</span>}
                        </label>
                        <input
                          type="text"
                          defaultValue={f.value || ""}
                          placeholder={`Enter ${f.label.toLowerCase()}`}
                          className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-xs text-zinc-800 focus:border-blue-500 focus:outline-none"
                        />
                      </div>
                    ))}
                    <button
                      onClick={() => {
                        setActionFormSubmitted(true);
                        onSendFollowUp("Submitted candidate details to GDG Chapter portal.");
                      }}
                      className="mt-2 w-full rounded-lg bg-blue-600 py-1.5 text-xs font-bold text-white shadow transition hover:bg-blue-700 active:scale-98"
                    >
                      Submit to Chapter Database
                    </button>
                  </div>
                </div>
              )}

              {/* Citations Grounding */}
              {turn?.citations && turn.citations.length > 0 && (
                <div className="border-t border-zinc-200/60 pt-2 text-[10px] text-zinc-400">
                  <span className="font-semibold text-zinc-500">Grounded in: </span>
                  {turn.citations.map((c, i) => (
                    <span
                      key={i}
                      className="inline-block rounded-md bg-blue-50/80 border border-blue-200/60 px-1.5 py-0.5 text-blue-700 font-medium mr-1.5 mb-1"
                    >
                      [{c.source_label}]
                    </span>
                  ))}
                </div>
              )}

              {/* Interactive Follow-up Prompt Chips */}
              {turn?.options && turn.options.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {turn.options.map((opt, i) => (
                    <button
                      key={i}
                      onClick={() => onSendFollowUp(opt)}
                      className="group flex items-center gap-1 rounded-full border border-zinc-200 bg-zinc-50/90 px-3 py-1 text-[11px] font-medium text-zinc-700 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700 transition shadow-2xs active:scale-95"
                    >
                      <span>{opt}</span>
                      <span className="text-zinc-400 group-hover:text-blue-600 transition">→</span>
                    </button>
                  ))}
                </div>
              )}

              {/* Copy & Status bar */}
              <div className="flex items-center justify-between pt-1">
                <span className="text-[10px] font-mono text-zinc-400">
                  {turn?.confidence_score ? `Confidence: ${(turn.confidence_score * 100).toFixed(0)}%` : "Verified GDG Engine"}
                </span>

                <button
                  onClick={() => onCopy(id, text)}
                  className="flex items-center gap-1 text-[10px] text-zinc-400 hover:text-zinc-700 transition"
                >
                  {isCopied ? (
                    <>
                      <Check className="h-3 w-3 text-emerald-500" />
                      <span className="text-emerald-600 font-medium">Copied to clipboard</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3 w-3" />
                      <span>Copy response</span>
                    </>
                  )}
                </button>
              </div>
            </motion.div>
          </AnimatePresence>
        )}
      </div>
    </motion.div>
  );
};
