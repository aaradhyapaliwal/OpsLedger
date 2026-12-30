import { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { api } from "../api";
import Badge from "../components/Badge";

export default function Knowledge() {
  const [docs, setDocs] = useState([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api.knowledge().then((d) => { setDocs(d); setSelected(d[0]); }).catch((e) => setError(e.message)); }, []);
  const filtered = useMemo(() => docs.filter((d) => `${d.doc_id} ${d.title} ${d.sections?.map((s) => s.section).join(" ")}`.toLowerCase().includes(query.toLowerCase())), [docs, query]);
  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 md:px-7">
      <div className="mb-6"><h2 className="text-2xl font-semibold">Knowledge Base</h2><p className="mt-1 text-sm text-slate-500">Actual operational policy documents used by retrieval and citations.</p></div>
      <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        <div className="font-semibold">Conflict-aware policy areas</div>
        <div className="mt-1 leading-6">POL-100 standard 30-day eligibility conflicts with POL-400 tier 45-day windows and POL-300 defective-item 90-day warranty. POL-101 dated addendum applies a 20% restocking fee after 14 days, with defective/Enterprise waivers. The backend policy engine resolves the applicable condition and final determination.</div>
      </div>
      {error && <div className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <aside className="rounded-xl border border-slate-200 bg-white">
          <div className="border-b border-slate-200 p-3"><div className="flex items-center gap-2 rounded-lg border border-slate-200 px-3"><Search size={15} className="text-slate-400" /><input value={query} onChange={(e) => setQuery(e.target.value)} className="w-full py-2 text-sm outline-none" placeholder="Search policies" /></div></div>
          <div className="max-h-[660px] overflow-y-auto p-2">{filtered.map((d) => <button key={d.doc_id} onClick={() => setSelected(d)} className={`w-full rounded-lg px-3 py-3 text-left ${selected?.doc_id === d.doc_id ? "bg-indigo-50" : "hover:bg-slate-50"}`}><div className="flex items-center justify-between"><span className="text-xs font-semibold text-indigo-700">{d.doc_id}</span><Badge tone="gray">v{d.version}</Badge></div><div className="mt-1 text-sm font-semibold">{d.title}</div><div className="mt-1 text-xs text-slate-500">{d.sections?.length} sections</div></button>)}</div>
        </aside>
        {selected ? <article className="rounded-xl border border-slate-200 bg-white p-6 md:p-8">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><Badge tone="indigo">{selected.doc_id}</Badge><h3 className="mt-3 text-2xl font-semibold">{selected.title}</h3></div><div className="text-right text-xs text-slate-500">Version {selected.version}<div>Effective {selected.effective_date}</div></div></div>
          {selected.supersedes && <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">Partially supersedes {selected.supersedes}</div>}
          <div className="mt-7 space-y-8">{selected.sections?.map((s) => <section key={s.section}><h4 className="border-b border-slate-200 pb-2 text-sm font-semibold">{s.section}</h4><p className="mt-3 text-sm leading-7 text-slate-700">{s.content}</p></section>)}</div>
        </article> : <div className="rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">Select a policy document.</div>}
      </div>
    </div>
  );
}
