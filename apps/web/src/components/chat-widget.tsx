"use client";

import { useState } from "react";
import { usePathname } from "next/navigation";
import { MessageCircle, X } from "lucide-react";
import { ChatPanel } from "./chat-panel";

export function ChatWidget() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  if (pathname.startsWith("/chat")) return null;

  return (
    <div className="fixed bottom-4 right-4 z-40">
      {open && (
        <div className="mb-3 w-[min(24rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-border bg-surface shadow-xl">
          <div className="flex items-center justify-between border-b border-border bg-brand px-3 py-2 text-white">
            <p className="text-sm font-medium">NeuroScan Assistant</p>
            <button onClick={() => setOpen(false)} aria-label="Close assistant">
              <X className="size-4" aria-hidden />
            </button>
          </div>
          <ChatPanel compact />
        </div>
      )}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          className="flex items-center gap-2 rounded-full bg-brand px-4 py-3 text-sm font-medium text-white shadow-lg hover:bg-brand-hover"
        >
          <MessageCircle className="size-4" aria-hidden /> Ask the assistant
        </button>
      )}
    </div>
  );
}
