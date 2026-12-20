"use client";

import { useEffect, useRef, useState } from "react";
import { Bot, ExternalLink, Send, User } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { ChatCitation } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Msg {
  role: "user" | "assistant";
  content: string;
  citations?: ChatCitation[];
  fallback?: boolean;
}

const SUGGESTIONS = [
  "What are the stages of Alzheimer's disease?",
  "What changes does an MRI show in Alzheimer's?",
  "How should I read my NeuroScan report?",
  "What does the Grad-CAM heatmap mean?",
];

export function ChatPanel({ reportId, compact = false }: { reportId?: string | null; compact?: boolean }) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, busy]);

  async function send(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: q }]);
    setBusy(true);
    try {
      const r = await api.chat(q, sessionId, reportId);
      setSessionId(r.session_id);
      setMessages((m) => [...m, { role: "assistant", content: r.answer, citations: r.citations, fallback: r.used_fallback }]);
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Something went wrong.";
      setMessages((m) => [...m, { role: "assistant", content: `Sorry — ${msg}` }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={cn("flex flex-col", compact ? "h-[28rem]" : "h-[36rem]")}>
      <div className="flex-1 space-y-3 overflow-y-auto p-3" aria-live="polite">
        {messages.length === 0 && (
          <div className="space-y-3 text-sm text-muted">
            <p>
              Hi! I answer questions about Alzheimer&apos;s disease, MRI and this project using a curated, cited knowledge
              base. I can&apos;t diagnose or give medication advice.
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => send(s)} className="rounded-full border border-border px-3 py-1 text-xs hover:border-brand hover:text-brand">
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={cn("flex gap-2", m.role === "user" && "flex-row-reverse")}>
            <div className={cn("mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full", m.role === "user" ? "bg-brand text-white" : "bg-brand-soft text-brand")}>
              {m.role === "user" ? <User className="size-4" aria-hidden /> : <Bot className="size-4" aria-hidden />}
            </div>
            <div className={cn("max-w-[85%] rounded-xl px-3 py-2 text-sm", m.role === "user" ? "bg-brand text-white" : "border border-border bg-surface")}>
              <p className="whitespace-pre-wrap">{m.content}</p>
              {m.citations && m.citations.length > 0 && (
                <ol className="mt-2 space-y-0.5 border-t border-border pt-2 text-xs text-muted">
                  {m.citations.map((c) => (
                    <li key={c.n}>
                      [{c.n}]{" "}
                      <a href={c.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 hover:text-brand">
                        {c.title} — {c.source} <ExternalLink className="size-3" aria-hidden />
                      </a>
                    </li>
                  ))}
                </ol>
              )}
              {m.fallback && <p className="mt-1 text-[11px] text-subtle">Knowledge-base answer (language model unavailable or daily limit reached).</p>}
            </div>
          </div>
        ))}
        {busy && <p className="pl-9 text-xs text-muted">Thinking…</p>}
        <div ref={endRef} />
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="border-t border-border p-2"
      >
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            maxLength={2000}
            placeholder="Ask about Alzheimer's, MRI, or your report…"
            className="flex-1 rounded-lg border border-border px-3 py-2 text-sm focus:border-brand focus:outline-none"
            aria-label="Message"
          />
          <button type="submit" disabled={busy || !input.trim()} className="rounded-lg bg-brand px-3 text-white disabled:opacity-50" aria-label="Send">
            <Send className="size-4" aria-hidden />
          </button>
        </div>
        <p className="mt-1 px-1 text-[11px] text-subtle">
          Don&apos;t share names, phone numbers or other personal details. Answers use a free AI service and are educational only — not medical advice. Emergency? Call 112.
        </p>
      </form>
    </div>
  );
}
