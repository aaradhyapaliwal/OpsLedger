import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { api } from "../api";
import Badge from "../components/Badge";

export default function Evaluations() {
  const [data, setData] = useState({ run_id: "", cases: [] });
  const [error, setError] = useState("");
  useEffect(() => { api.evaluations().then(setData).catch((e) => setError(e.message)); }, []);
  const passed = data.cases.filter((c) => c.passed).length;
  const failed = data.cases.length - passed;
  const rate = data.cases.length ? Math.round(passed / data.cases.length * 100) : 0;
  const groups = useMemo(() => Object.values(data.cases.reduce((acc, c) => {
    acc[c.group] ||= [];
    acc[c.group].push(c);
    return acc;
  }, {})), [data.cases]);
  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 md:px-7">
      <div className="mb-6"><h2 className="text-2xl font-semibold">Evaluations</h2><p className="mt-1 text-sm text-slate-500">Latest persisted evaluation run from the deterministic runner.</p></div>
      {error && <div className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-4 sm:grid-cols-4">
        {[["Total cases",data.cases.length,"gray"],["Passed",passed,"green"],["Failed",failed,"red"],["Pass rate",`${rate}%`,"indigo"]].map(([l,v,t]) => <div key={l} className="rounded-xl border border-slate-200 bg-white p-4"><div className="text-xs font-semibold text-slate-500">{l}</div><div className="mt-3 text-3xl font-semibold">{v}</div><Badge tone={t}>{l}</Badge></div>)}
      </div>
      {!data.cases.length ? <div className="mt-6 rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">No evaluation run has been persisted. Run <code>python -m eval.run</code> from the backend directory.</div> :
        <div className="mt-6 space-y-5">{groups.map((cases) => <section key={cases[0].group} className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4"><h3 className="font-semibold">{cases[0].group}</h3><Badge tone={cases.every((c) => c.passed) ? "green" : "red"}>{cases.filter((c) => c.passed).length}/{cases.length} passed</Badge></div>
          <div className="divide-y divide-slate-100">{cases.map((c) => <div key={c.case_name} className="flex gap-3 px-5 py-4">{c.passed ? <CheckCircle2 size={18} className="mt-0.5 text-emerald-600" /> : <XCircle size={18} className="mt-0.5 text-red-600" />}<div><div className="text-sm font-semibold">{c.case_name}</div><div className="mt-1 text-xs leading-5 text-slate-500">{c.detail}</div></div></div>)}</div>
        </section>)}</div>}
    </div>
  );
}
