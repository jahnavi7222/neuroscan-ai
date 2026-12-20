import type { Metadata } from "next";
import { ChatPanel } from "@/components/chat-panel";
import { Card } from "@/components/ui";

export const metadata: Metadata = { title: "Assistant" };

export default function ChatPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-2xl font-semibold">NeuroScan Assistant</h1>
      <p className="mt-1 text-sm text-muted">
        Ask about Alzheimer&apos;s disease, MRI findings, the stages, caregiving, or how to read your report. Every answer is grounded in a curated
        knowledge base with sources.
      </p>
      <Card className="mt-6 p-0">
        <ChatPanel />
      </Card>
    </div>
  );
}
