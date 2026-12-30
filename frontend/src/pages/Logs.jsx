import { AlertTriangle, CheckCircle2, RotateCcw, Wrench } from "lucide-react";
import Badge from "../components/Badge";

export default function Logs({ logs }) {
  return (
    <div className="mx-auto max-w-[1200px] px-4 py-6 md:px-7">
      <div className="mb-6"><h2 className="text-2xl font-semibold">Execution Logs</h2><p className="mt-1 text-sm text-slate-500">Actual tool calls and outcomes captured during this browser session.</p></div>
      {!logs.length ? <div className="rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">No execution events yet. Send a message in the AI Support Agent to capture tool calls.</div> :
        <div className="rounded-xl border border-slate-200 bg-white">
          <div className="divide-y divide-slate-100">{logs.map((l, i) => {
            const success = l.found !== false && l.verdict !== "escalate";
            return <div key={i} className="flex gap-4 px-5 py-4"><div className={`grid size-9 shrink-0 place-items-center rounded-lg ${success ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>{l.tool === "order_lookup" ? <Wrench size={17} /> : l.tool === "eligibility_engine" ? <CheckCircle2 size={17} /> : <RotateCcw size={17} />}</div><div className="min-w-0 flex-1"><div className="flex items-center justify-between gap-3"><div className="font-semibold">{l.tool}</div><Badge tone={success ? "green" : "amber"}>{success ? "Success" : "Review"}</Badge></div><div className="mt-2 text-xs text-slate-500">Input: {JSON.stringify(l.input || {})}</div>{l.verdict && <div className="mt-2 text-sm">Verdict <strong>{l.verdict}</strong>{l.amount != null && ` · $${l.amount.toFixed(2)}`}</div>}{l.found !== undefined && <div className="mt-2 text-sm">Found: {String(l.found)}</div>}</div></div>;
          })}</div>
        </div>}
      <div className="mt-4 flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-5 text-slate-500"><AlertTriangle size={15} className="mt-0.5 shrink-0" />The backend does not currently persist a complete execution timeline. This page displays only actual tool-call data returned by chat responses during the current browser session.</div>
    </div>
  );
}
