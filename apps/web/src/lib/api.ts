"use client";

import { getSupabase, supabaseConfigured } from "./supabase/client";
import type { AnalysisResult, ChatCitation } from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8080").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function authHeader(): Promise<Record<string, string>> {
  if (!supabaseConfigured()) return {};
  const { data } = await getSupabase().auth.getSession();
  return data.session ? { Authorization: `Bearer ${data.session.access_token}` } : {};
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = 90_000): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      signal: ctrl.signal,
      headers: { ...(init.headers ?? {}), ...(await authHeader()) },
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new ApiError(res.status, body.detail ?? `Request failed (${res.status})`);
    return body as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    if ((e as Error).name === "AbortError") throw new ApiError(504, "The model server took too long to respond.");
    throw new ApiError(0, "Could not reach the model server. It may be waking up — please retry in a few seconds.");
  } finally {
    clearTimeout(timer);
  }
}

export interface ChatResponse {
  answer: string;
  citations: ChatCitation[];
  provider: string;
  used_fallback: boolean;
  session_id: string | null;
}

export const api = {
  health: () => request<{ status: string; model_version: string }>("/health", {}, 30_000),
  demoPredict: (file: Blob, name = "slice.png") => {
    const fd = new FormData();
    fd.append("file", file, name);
    return request<AnalysisResult>("/v1/demo/predict", { method: "POST", body: fd });
  },
  analyzeScan: (scanId: string) => request<AnalysisResult>(`/v1/scans/${scanId}/analyze`, { method: "POST" }),
  reportPdf: (reportId: string) =>
    request<{ url: string; pdf_path: string }>(`/v1/reports/${reportId}/pdf`, { method: "POST" }),
  chat: (message: string, sessionId?: string | null, reportId?: string | null) =>
    request<ChatResponse>("/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId ?? null, report_id: reportId ?? null }),
    }),
};
