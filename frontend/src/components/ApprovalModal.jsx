import { AlertTriangle, Check, X } from "lucide-react";
import Badge from "./Badge";

export default function ApprovalModal({ pending, preview, busy, onCancel, onApprove }) {
  if (!pending) return null;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/55 p-4">
      <section role="dialog" aria-modal="true" aria-labelledby="approval-title"
        className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-5">
          <div>
            <div className="flex items-center gap-2 text-amber-700">
              <AlertTriangle size={18} />
              <span className="text-xs font-bold uppercase tracking-wide">Human approval required</span>
            </div>
            <h2 id="approval-title" className="mt-2 text-xl font-semibold text-slate-900">Approve refund</h2>
          </div>
          <button onClick={onCancel} disabled={busy} aria-label="Close approval"
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
            <X size={18} />
          </button>
        </div>
        <div className="px-6 py-5">
          <div className="grid grid-cols-2 gap-5 text-sm">
            <div><span className="text-slate-500">Order</span><div className="mt-1 font-semibold">{pending.order_id}</div></div>
            <div><span className="text-slate-500">Customer</span><div className="mt-1 font-semibold">{preview?.customer_name || "Loading…"}</div></div>
            <div><span className="text-slate-500">Amount</span><div className="mt-1 text-lg font-semibold">${pending.amount.toFixed(2)} {pending.currency}</div></div>
            <div><span className="text-slate-500">Eligibility</span><div className="mt-1"><Badge tone="green">{preview?.eligibility_status || "eligible"}</Badge></div></div>
          </div>
          <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">Deterministic reasons</div>
            <ul className="mt-3 space-y-2 text-sm text-slate-700">
              {(preview?.reasons || pending.reasons).map((reason, i) => <li key={i} className="flex gap-2"><Check size={15} className="mt-0.5 shrink-0 text-emerald-600" />{reason}</li>)}
            </ul>
          </div>
        </div>
        <div className="flex justify-end gap-3 border-t border-slate-200 px-6 py-4">
          <button onClick={onCancel} disabled={busy} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold hover:bg-slate-50">Cancel</button>
          <button onClick={onApprove} disabled={busy || !preview} className="rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50">
            {busy ? "Executing…" : "Approve refund"}
          </button>
        </div>
      </section>
    </div>
  );
}
