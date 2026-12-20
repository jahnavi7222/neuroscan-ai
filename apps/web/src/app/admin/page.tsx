"use client";

import { useCallback, useEffect, useState } from "react";
import { RoleGate } from "@/components/role-gate";
import { Alert, Button, Card, CardTitle, PageHeader, Select, Spinner, Stat } from "@/components/ui";
import { CLASSES, CLASS_LABEL } from "@/lib/constants";
import { getSupabase } from "@/lib/supabase/client";
import type { Patient, Profile, Role } from "@/lib/types";
import { pct } from "@/lib/utils";

interface Stats {
  users: number;
  doctors: number;
  patients: number;
  scans: number;
  scans_last_30d: number;
  reports_finalized: number;
  reports_pending: number;
  doctor_agreement_rate: number | null;
  class_distribution: Record<string, number>;
  chat_messages_today: number;
}

function AdminHome({ myId }: { myId: string }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [users, setUsers] = useState<Profile[] | null>(null);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [msg, setMsg] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [assign, setAssign] = useState({ doctor: "", patient: "" });

  const load = useCallback(() => {
    const sb = getSupabase();
    return Promise.all([
      sb.rpc("admin_stats"),
      sb.from("profiles").select("id, role, full_name, email, phone").order("created_at"),
      sb.from("patients").select("*").order("full_name"),
    ]).then(([s, u, p]) => {
      setStats(s.data as Stats);
      setUsers((u.data as Profile[]) ?? []);
      setPatients((p.data as Patient[]) ?? []);
    });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function setRole(id: string, role: Role) {
    const { error } = await getSupabase().rpc("admin_set_role", { p_user_id: id, p_role: role });
    setMsg(error ? { kind: "error", text: error.message } : { kind: "success", text: "Role updated." });
    load();
  }

  async function assignDoctor() {
    const { error } = await getSupabase()
      .from("doctor_patients")
      .upsert({ doctor_id: assign.doctor, patient_id: assign.patient }, { onConflict: "doctor_id,patient_id" });
    setMsg(error ? { kind: "error", text: error.message } : { kind: "success", text: "Doctor assigned to patient." });
  }

  if (!stats || !users) return <Spinner />;
  const doctors = users.filter((u) => u.role === "doctor");
  const totalPred = Object.values(stats.class_distribution).reduce((a, b) => a + b, 0);

  return (
    <div className="space-y-6">
      <PageHeader title="Administration" sub="Users, roles, assignments and platform usage." />
      {msg && <Alert kind={msg.kind} title={msg.text} />}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Users" value={stats.users} hint={`${stats.doctors} doctors`} />
        <Stat label="Patients" value={stats.patients} />
        <Stat label="Scans" value={stats.scans} hint={`${stats.scans_last_30d} in last 30 days`} />
        <Stat label="Reports finalized" value={stats.reports_finalized} hint={`${stats.reports_pending} pending`} />
        <Stat label="Doctor–AI agreement" value={pct(stats.doctor_agreement_rate)} hint="finalized class = AI class" />
        <Stat label="Assistant messages today" value={stats.chat_messages_today} />
      </div>

      <Card>
        <CardTitle sub="Ensemble predictions across all analysed scans">Prediction distribution</CardTitle>
        <table className="w-full max-w-md text-sm">
          <tbody>
            {CLASSES.map((c) => (
              <tr key={c} className="border-b border-border last:border-0">
                <td className="py-1.5">{CLASS_LABEL[c]}</td>
                <td className="tabular py-1.5 text-right">{stats.class_distribution[c] ?? 0}</td>
                <td className="tabular py-1.5 pl-4 text-right text-muted">{totalPred ? pct((stats.class_distribution[c] ?? 0) / totalPred, 0) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <Card>
        <CardTitle sub="Give an existing patient access to a doctor.">Assign doctor to patient</CardTitle>
        <div className="flex flex-wrap gap-3">
          <Select value={assign.doctor} onChange={(e) => setAssign({ ...assign, doctor: e.target.value })} className="w-60" aria-label="Doctor">
            <option value="">Doctor…</option>
            {doctors.map((d) => <option key={d.id} value={d.id}>{d.full_name || d.email}</option>)}
          </Select>
          <Select value={assign.patient} onChange={(e) => setAssign({ ...assign, patient: e.target.value })} className="w-60" aria-label="Patient">
            <option value="">Patient…</option>
            {patients.map((p) => <option key={p.id} value={p.id}>{p.full_name} ({p.mrn})</option>)}
          </Select>
          <Button onClick={assignDoctor} disabled={!assign.doctor || !assign.patient}>Assign</Button>
        </div>
      </Card>

      <Card>
        <CardTitle sub="Promoting a user to doctor creates their doctor profile. Role changes are audited.">Users</CardTitle>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
                <th className="py-2 pr-4 font-medium">Name</th>
                <th className="py-2 pr-4 font-medium">E-mail</th>
                <th className="py-2 font-medium">Role</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-border last:border-0">
                  <td className="py-2 pr-4">{u.full_name || "—"}</td>
                  <td className="py-2 pr-4 text-muted">{u.email}</td>
                  <td className="py-2">
                    <Select
                      value={u.role}
                      disabled={u.id === myId}
                      onChange={(e) => setRole(u.id, e.target.value as Role)}
                      className="w-36 py-1"
                      aria-label={`Role for ${u.full_name || u.email}`}
                    >
                      <option value="patient">Patient</option>
                      <option value="doctor">Doctor</option>
                      <option value="admin">Admin</option>
                    </Select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

export default function AdminPage() {
  return <RoleGate roles={["admin"]}>{({ user }) => <AdminHome myId={user!.id} />}</RoleGate>;
}
