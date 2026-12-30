import { Activity, Bot, ShieldCheck } from "lucide-react";
import Badge from "../components/Badge";

export default function Settings({ chaosMode, setChaosMode, health }) {
  return (
    <div className="mx-auto max-w-[900px] px-4 py-6 md:px-7">
      <div className="mb-6"><h2 className="text-2xl font-semibold">Settings</h2><p className="mt-1 text-sm text-slate-500">Relevant runtime status and controls. Secret keys are never exposed.</p></div>
      <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
        <section className="flex items-start justify-between gap-6 p-5"><div><div className="flex items-center gap-2 font-semibold"><ShieldCheck size={17} />Chaos Mode</div><p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">Enable deterministic 503 and timeout scenarios for ORD-9001 and ORD-9002.</p></div><label className="flex items-center gap-2 text-sm font-semibold"><input type="checkbox" checked={chaosMode} onChange={(e) => setChaosMode(e.target.checked)} className="accent-amber-600" />{chaosMode ? "On" : "Off"}</label></section>
        <section className="flex items-start justify-between gap-6 p-5"><div><div className="flex items-center gap-2 font-semibold"><Bot size={17} />AI provider</div><p className="mt-2 text-sm text-slate-500">Provider status reported by the backend.</p></div><Badge tone={health?.llm_provider === "none" ? "gray" : "indigo"}>{health?.llm_provider || "Unavailable"}</Badge></section>
        <section className="flex items-start justify-between gap-6 p-5"><div><div className="flex items-center gap-2 font-semibold"><Activity size={17} />Backend connectivity</div><p className="mt-2 text-sm text-slate-500">Health endpoint status.</p></div><Badge tone={health?.status === "ok" ? "green" : "red"}>{health?.status || "Unavailable"}</Badge></section>
        <section className="p-5"><div className="font-semibold">Application information</div><div className="mt-3 grid gap-3 text-sm sm:grid-cols-2"><div><span className="text-slate-500">Product</span><div className="font-medium">OpsLedger</div></div><div><span className="text-slate-500">Runtime</span><div className="font-medium">React + FastAPI</div></div><div><span className="text-slate-500">LLM fallback</span><div className="font-medium">Deterministic, no API key</div></div><div><span className="text-slate-500">Database</span><div className="font-medium">SQLite / SQLAlchemy</div></div></div></section>
      </div>
    </div>
  );
}
