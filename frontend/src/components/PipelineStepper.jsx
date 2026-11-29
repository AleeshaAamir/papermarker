import React from "react";
import { AlertTriangle, CheckCircle2, Circle, Loader2 } from "lucide-react";

const STAGES = [
  { code: "STEP_4", label: "Load Paper" },
  { code: "STEP_5", label: "OCR Scan" },
  { code: "STEP_6A", label: "Rubric" },
  { code: "STEP_6B", label: "Model Solution" },
  { code: "STEP_6C", label: "Evaluation" },
  { code: "SAVE_DB", label: "Saved" },
];

export default function PipelineStepper({ logs = [], running = false, status }) {
  const logMap = Object.fromEntries(logs.map((l) => [l.step_code, l]));

  return (
    <div className="rounded-2xl border border-slate-800/80 bg-[#0d1424]/90 p-4 shadow-lg">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          AI Grading Progress
        </span>
        {status === "MANUAL_REVIEW_REQUIRED" && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/15 px-3 py-0.5 text-xs font-medium text-amber-300">
            <AlertTriangle className="h-3.5 w-3.5" />
            Low Legibility — Routed to Manual Review
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
        {STAGES.map((stage, idx) => {
          const entry = logMap[stage.code];
          const isWarn = entry?.status === "warning";
          const isDone = entry?.status === "completed";
          const isActive =
            running && !entry && (idx === 0 || Boolean(logMap[STAGES[idx - 1].code]));

          let cardCls = "border-slate-800/80 bg-slate-950/60 text-slate-400";
          let icon = <Circle className="h-4 w-4 text-slate-600" />;

          if (isDone) {
            cardCls = "border-emerald-500/35 bg-emerald-500/10 text-emerald-200";
            icon = <CheckCircle2 className="h-4 w-4 text-emerald-400" />;
          } else if (isWarn) {
            cardCls = "border-amber-500/45 bg-amber-500/15 text-amber-200";
            icon = <AlertTriangle className="h-4 w-4 text-amber-400" />;
          } else if (running || isActive) {
            cardCls = "border-cyan-500/40 bg-cyan-500/10 text-cyan-200";
            icon = <Loader2 className="h-4 w-4 animate-spin text-cyan-400" />;
          }

          return (
            <div
              key={stage.code}
              className={`flex items-center justify-between rounded-xl border px-3 py-2.5 transition-all ${cardCls}`}
            >
              <div className="flex items-center gap-2">
                {icon}
                <span className="text-xs font-semibold leading-tight">{stage.label}</span>
              </div>
              <span className="text-[10px] opacity-75">
                {entry ? `${entry.duration_ms}ms` : running ? "..." : ""}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
