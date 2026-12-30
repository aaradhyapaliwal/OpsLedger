import { useMemo, useState } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";
import Badge from "../components/Badge";

function refundTone(status) {
  return status === "completed" ? "green" : status === "failed" ? "red" : status === "pending" ? "amber" : "gray";
}

export default function Orders({ orders }) {
  const [query, setQuery] = useState("");
  const [refundFilter, setRefundFilter] = useState("all");
  const [detail, setDetail] = useState(null);
  const filtered = useMemo(() => orders.filter((o) =>
    (`${o.order_id} ${o.customer} ${o.tier}`).toLowerCase().includes(query.toLowerCase())
    && (refundFilter === "all" || o.refund_status === refundFilter)
  ), [orders, query, refundFilter]);
  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 md:px-7">
      <div className="mb-6"><h2 className="text-2xl font-semibold">Orders & refunds</h2><p className="mt-1 text-sm text-slate-500">Read-only live records · refreshes every 5 seconds</p></div>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <div className="flex flex-1 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3"><Search size={16} className="text-slate-400" /><input value={query} onChange={(e) => setQuery(e.target.value)} className="w-full py-2.5 text-sm outline-none" placeholder="Search order, customer or tier" /></div>
        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3"><SlidersHorizontal size={16} className="text-slate-400" /><select value={refundFilter} onChange={(e) => setRefundFilter(e.target.value)} className="py-2.5 text-sm outline-none"><option value="all">All refund states</option><option value="none">No refund</option><option value="pending">Pending</option><option value="completed">Completed</option><option value="failed">Failed</option></select></div>
      </div>
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[920px] text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr>{["Order","Customer","Amount","Order status","Shipment","Refund"].map((x) => <th key={x} className="px-5 py-3.5">{x}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100">{filtered.map((o) => <tr key={o.order_id} onClick={() => setDetail(o)} className="cursor-pointer hover:bg-indigo-50/30">
              <td className="px-5 py-4 font-semibold text-indigo-700">{o.order_id}</td><td className="px-5 py-4">{o.customer}<div className="mt-1 text-xs text-slate-500">{o.tier}</div></td>
              <td className="px-5 py-4 font-medium">${o.amount.toFixed(2)} {o.currency}</td><td className="px-5 py-4"><Badge tone={o.status === "cancelled" ? "red" : "gray"}>{o.status}</Badge></td>
              <td className="px-5 py-4">{o.shipment_status || "—"}</td><td className="px-5 py-4"><Badge tone={refundTone(o.refund_status)}>{o.refund_status}</Badge></td>
            </tr>)}</tbody>
          </table>
        </div>
        {!filtered.length && <div className="p-10 text-center text-sm text-slate-500">No orders match the current search and filter.</div>}
      </section>
      {detail && <div className="fixed inset-0 z-50 bg-slate-950/40"><button className="absolute inset-0" onClick={() => setDetail(null)} /><section className="absolute inset-y-0 right-0 w-full max-w-md bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between"><h3 className="text-lg font-semibold">Order detail</h3><button onClick={() => setDetail(null)}><X size={18} /></button></div>
        <div className="mt-6 space-y-5 text-sm">{[
          ["Order", detail.order_id],["Customer", detail.customer],["Tier", detail.tier],["Amount", `$${detail.amount.toFixed(2)} ${detail.currency}`],["Order status", detail.status],["Shipment", detail.shipment_status || "Unavailable"],["Refund", detail.refund_status],["Refund amount", `$${detail.refund_amount.toFixed(2)} ${detail.currency}`],
        ].map(([label,value]) => <div key={label} className="flex justify-between border-b border-slate-100 pb-3"><span className="text-slate-500">{label}</span><span className="font-medium">{value}</span></div>)}</div>
      </section></div>}
    </div>
  );
}
