import {
  Activity, Bot, BookOpen, ChevronRight, CircleGauge, ClipboardCheck,
  ClipboardList, Menu, Settings, ShieldCheck, X,
} from "lucide-react";
import { useState } from "react";

const nav = [
  { id: "overview", label: "Overview", icon: CircleGauge },
  { id: "agent", label: "AI Support Agent", icon: Bot },
  { id: "orders", label: "Orders & Refunds", icon: ClipboardList },
  { id: "knowledge", label: "Knowledge Base", icon: BookOpen },
  { id: "evaluations", label: "Evaluations", icon: ClipboardCheck },
  { id: "logs", label: "Execution Logs", icon: Activity },
];

const titles = {
  overview: "Overview",
  agent: "AI Support Agent",
  orders: "Orders & Refunds",
  knowledge: "Knowledge Base",
  evaluations: "Evaluations",
  logs: "Execution Logs",
  settings: "Settings",
};

export default function Shell({ page, setPage, chaosMode, setChaosMode, health, children }) {
  const [open, setOpen] = useState(false);
  const Sidebar = (
    <aside className="flex h-full w-[248px] flex-col bg-[#171B2E] text-slate-300">
      <div className="px-5 py-6">
        <div className="flex items-center gap-3">
          <div className="grid size-9 place-items-center rounded-xl bg-indigo-600 text-white"><ShieldCheck size={20} /></div>
          <div><div className="text-[15px] font-semibold text-white">OpsLedger</div><div className="text-[10px] uppercase tracking-[0.14em] text-slate-500">AI operations</div></div>
        </div>
      </div>
      <nav className="flex-1 px-3">
        <div className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-600">Workspace</div>
        {nav.map((item) => {
          const Icon = item.icon;
          const active = page === item.id;
          return (
            <button key={item.id} onClick={() => { setPage(item.id); setOpen(false); }}
              className={`mb-1 flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${active ? "bg-indigo-600/20 text-white" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"}`}>
              <Icon size={18} className={active ? "text-indigo-400" : ""} />
              <span>{item.label}</span>
              {active && <ChevronRight size={15} className="ml-auto text-indigo-400" />}
            </button>
          );
        })}
      </nav>
      <div className="border-t border-white/10 p-3">
        <button onClick={() => setPage("settings")} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 hover:bg-white/5 hover:text-white">
          <Settings size={18} /> Settings
        </button>
        <div className="mt-3 flex items-center gap-3 rounded-lg px-3 py-3">
        <div className={`grid size-8 place-items-center rounded-full ${health?.status === "ok" ? "bg-emerald-500/15 text-emerald-400" : "bg-red-500/15 text-red-400"}`}><Activity size={16} /></div>
        <div><div className="text-xs font-semibold text-slate-200">{health?.status === "ok" ? "System operational" : "Backend unavailable"}</div><div className="text-[10px] text-slate-500">{health?.status === "ok" ? "Health endpoint connected" : "Health endpoint not reachable"}</div></div>
        </div>
      </div>
    </aside>
  );

  return (
    <div className="min-h-screen bg-[#F7F8FA] text-[#202638]">
      <div className="hidden h-screen fixed inset-y-0 left-0 lg:block">{Sidebar}</div>
      {open && <div className="fixed inset-0 z-50 lg:hidden"><button className="absolute inset-0 bg-slate-950/50" onClick={() => setOpen(false)} /><div className="relative h-full w-[248px]">{Sidebar}<button onClick={() => setOpen(false)} className="absolute right-3 top-3 text-slate-400"><X /></button></div></div>}
      <div className="lg:pl-[248px]">
        <header className="sticky top-0 z-30 flex h-16 items-center border-b border-slate-200 bg-white/95 px-4 backdrop-blur md:px-7">
          <button onClick={() => setOpen(true)} className="mr-3 rounded-lg p-2 text-slate-500 lg:hidden"><Menu size={20} /></button>
          <div className="min-w-0">
            <div className="text-xs text-slate-400">OpsLedger / <span className="text-slate-600">{titles[page]}</span></div>
            <h1 className="truncate text-sm font-semibold text-slate-800">{titles[page]}</h1>
          </div>
          <div className="ml-auto flex items-center gap-3">
            <label className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs font-semibold ${chaosMode ? "border-amber-300 bg-amber-50 text-amber-800" : "border-slate-200 text-slate-600"}`}>
              <input type="checkbox" checked={chaosMode} onChange={(e) => setChaosMode(e.target.checked)} className="accent-amber-600" />
              Chaos Mode
            </label>
          </div>
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
