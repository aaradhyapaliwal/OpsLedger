import { AlertTriangle, CheckCircle2, Clock3, Package, ReceiptText, ShieldCheck } from "lucide-react";
import Badge from "../components/Badge";

export default function Overview({ orders, messages, pending, health, setPage }) {
  const completed = orders.filter((o) => o.refund_status === "completed").length;
  const refundRequests = messages.filter((m) => m.role === "user" && /refund|money back|return/i.test(m.content)).length;
  const escalated = messages.filter((m) => m.escalated).length;
  const metrics = [
    { label: "Total orders", value: orders.length, detail: "Seeded operational records", icon: Package },
    { label: "Refund requests", value: refundRequests, detail: "Current conversation requests", icon: ReceiptText },
    { label: "Completed refunds", value: completed, detail: "Confirmed by backend status", icon: CheckCircle2 },
    { label: "Pending approvals", value: pending ? 1 : 0, detail: pending ? "Approval modal active" : "No active approval", icon: Clock3 },
    { label: "Escalated requests", value: escalated, detail: "Agent escalation states", icon: AlertTriangle },
  ];
  const recent = messages.slice(-6).reverse();
  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 md:px-7">
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div><h2 className="text-2xl font-semibold text-slate-900">Operational overview</h2><p className="mt-1 text-sm text-slate-500">Live platform state from the current backend and conversation.</p></div>
        <button onClick={() => setPage("agent")} className="rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800">Open AI Support Agent</button>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {metrics.map((m) => {
          const Icon = m.icon;
          return <div key={m.label} className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-center justify-between"><span className="text-xs font-semibold text-slate-500">{m.label}</span><Icon size={17} className="text-indigo-600" /></div>
            <div className="mt-3 text-3xl font-semibold text-slate-900">{m.value}</div>
            <div className="mt-2 text-xs leading-5 text-slate-500">{m.detail}</div>
          </div>;
        })}
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[1.45fr_.55fr]">
        <section className="rounded-xl border border-slate-200 bg-white">
          <div className="border-b border-slate-200 px-5 py-4"><h3 className="font-semibold">Recent activity</h3><p className="text-xs text-slate-500">Current conversation and system states</p></div>
          <div className="divide-y divide-slate-100">
            {recent.length ? recent.map((m, i) => <div key={i} className="flex items-start gap-3 px-5 py-4">
              <div className={`mt-1 size-2 rounded-full ${m.escalated ? "bg-red-500" : m.role === "system" ? "bg-amber-500" : "bg-indigo-500"}`} />
              <div className="min-w-0 flex-1"><div className="text-xs font-semibold uppercase text-slate-400">{m.role}</div><div className="mt-1 truncate text-sm text-slate-700">{m.content}</div></div>
              {m.escalated && <Badge tone="red">Escalated</Badge>}
            </div>) : <div className="px-5 py-10 text-sm text-slate-500">No activity yet. Open the AI Support Agent to begin.</div>}
          </div>
        </section>
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2"><ShieldCheck size={18} className="text-emerald-600" /><h3 className="font-semibold">System health</h3></div>
          <div className="mt-5 space-y-4 text-sm">
            <div className="flex justify-between"><span className="text-slate-500">API status</span><Badge tone={health?.status === "ok" ? "green" : "red"}>{health?.status || "Unavailable"}</Badge></div>
            <div className="flex justify-between"><span className="text-slate-500">LLM provider</span><span className="font-medium">{health?.llm_provider || "Unavailable"}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Chaos default</span><span className="font-medium">{health?.chaos_default ? "On" : "Off"}</span></div>
          </div>
        </section>
      </div>
    </div>
  );
}
