import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy" };

export default function PrivacyPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-4 text-sm text-muted">
      <h1 className="text-2xl font-semibold text-foreground">Privacy &amp; data handling</h1>
      <p>NeuroScan AI is an academic demonstration. The public deployment contains only synthetic demo patients. Please do not upload real patient data.</p>
      <ul className="list-disc space-y-2 pl-5">
        <li><strong className="text-foreground">Demo uploads</strong> (Try the model) are processed in memory and never stored.</li>
        <li><strong className="text-foreground">Accounts</strong> are managed by Supabase Auth. Clinical records, scans and reports are protected by row-level security: patients see only their own records and only reports a doctor has finalized; doctors see only patients assigned to them.</li>
        <li><strong className="text-foreground">Files</strong> are stored in private buckets and shared only through signed links that expire within five minutes.</li>
        <li><strong className="text-foreground">Assistant</strong>: names, phone numbers, e-mail addresses and IDs are removed from messages before they are sent to the free AI service (Groq). Only the predicted class and confidence of your own finalized report are shared — never your name or record.</li>
        <li><strong className="text-foreground">Retention</strong>: you can ask an administrator to delete your account and records at any time.</li>
      </ul>
    </div>
  );
}
