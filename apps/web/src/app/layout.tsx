import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import { ChatWidget } from "@/components/chat-widget";
import { SiteHeader } from "@/components/site-header";
import { DISCLAIMER } from "@/lib/constants";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "NeuroScan AI — Alzheimer's prediction from MRI", template: "%s · NeuroScan AI" },
  description:
    "Research platform: ResNet18 + Swin Transformer ensemble predicts Alzheimer's disease stage from brain MRI with Grad-CAM explanations. Academic project, not a diagnosis.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <SiteHeader />
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
        <footer className="border-t border-border bg-surface">
          <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-xs text-muted sm:flex-row sm:items-center sm:justify-between">
            <p className="max-w-2xl">{DISCLAIMER}</p>
            <p className="flex gap-4">
              <Link href="/about" className="hover:text-brand">About & references</Link>
              <Link href="/privacy" className="hover:text-brand">Privacy</Link>
            </p>
          </div>
        </footer>
        <ChatWidget />
      </body>
    </html>
  );
}
