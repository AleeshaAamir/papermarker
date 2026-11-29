import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Play,
  Plus,
  Sparkles,
} from "lucide-react";

const STATUS_BADGE = {
  PENDING_AI: {
    label: "Pending Grading",
    dot: "bg-amber-400",
    cls: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  },
  PENDING_TEACHER_REVIEW: {
    label: "Ready for Review",
    dot: "bg-emerald-400",
    cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  },
  MANUAL_REVIEW_REQUIRED: {
    label: "Needs Manual Check",
    dot: "bg-rose-400",
    cls: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  },
};

export default function QueueView({
  segments,
  stats,
  statusFilter,
  onFilterChange,
  onOpenSegment,
  onOpenUpload,
}) {
  const cards = [
    {
      title: "Total Submissions",
      value: stats.total ?? 0,
      iconBg: "bg-blue-500/15 text-blue-400 ring-1 ring-blue-500/30",
      glow: "hover:border-blue-500/40",
      ring: "border-blue-500/60 bg-blue-950/20",
      icon: FileText,
      filter: "ALL",
    },
    {
      title: "Pending Grading",
      value: stats.pending_ai ?? 0,
      iconBg: "bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/30",
      glow: "hover:border-amber-500/40",
      ring: "border-amber-500/60 bg-amber-950/20",
      icon: Clock,
      filter: "PENDING_AI",
    },
    {
      title: "Graded & Ready",
      value: stats.pending_teacher_review ?? 0,
      iconBg: "bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30",
      glow: "hover:border-emerald-500/40",
      ring: "border-emerald-500/60 bg-emerald-950/20",
      icon: CheckCircle2,
      filter: "PENDING_TEACHER_REVIEW",
    },
    {
      title: "Flagged Sheets",
      value: stats.manual_review_required ?? 0,
      iconBg: "bg-rose-500/15 text-rose-400 ring-1 ring-rose-500/30",
      glow: "hover:border-rose-500/40",
      ring: "border-rose-500/60 bg-rose-950/20",
      icon: AlertTriangle,
      filter: "MANUAL_REVIEW_REQUIRED",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Evaluation Queue
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Upload an answer script or select a submission below to run automated AI evaluation.
          </p>
        </div>
        <button
          onClick={onOpenUpload}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-cyan-500/20 transition-all hover:brightness-110 active:scale-[0.99]"
        >
          <Plus className="h-4 w-4" />
          Upload Answer Sheet
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          const active = statusFilter === card.filter;
          return (
            <button
              key={card.title}
              onClick={() => onFilterChange(card.filter)}
              className={`group rounded-2xl border p-5 text-left transition-all ${
                active
                  ? card.ring
                  : `border-slate-800/80 bg-[#0d1424]/90 ${card.glow}`
              }`}
            >
              <div className="flex items-center justify-between">
                <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${card.iconBg}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <span className="text-3xl font-extrabold tracking-tight text-white">
                  {card.value}
                </span>
              </div>
              <div className="mt-3 text-xs font-medium text-slate-400 group-hover:text-slate-200">
                {card.title}
              </div>
            </button>
          );
        })}
      </div>

      {/* Submissions Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-800/80 bg-[#0d1424]/90 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800/80 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-4 w-4 text-cyan-400" />
            <span className="text-sm font-semibold text-white">
              Anonymized Submissions
            </span>
          </div>
          <span className="rounded-full bg-slate-800/80 px-3 py-1 text-xs font-medium text-slate-300">
            {segments.length} paper{segments.length === 1 ? "" : "s"}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800/80 bg-slate-900/70 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <th className="px-5 py-3.5">Paper ID</th>
                <th className="px-5 py-3.5">Subject</th>
                <th className="px-5 py-3.5">Question</th>
                <th className="px-5 py-3.5">Score</th>
                <th className="px-5 py-3.5">OCR Legibility</th>
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {segments.map((seg) => {
                const badge = STATUS_BADGE[seg.status] || STATUS_BADGE.PENDING_AI;
                const isPending = seg.status === "PENDING_AI";
                const hasScore =
                  seg.ai_suggested_marks !== null && seg.ai_suggested_marks !== undefined;
                const pct = hasScore && seg.max_marks ? (seg.ai_suggested_marks / seg.max_marks) * 100 : 0;

                return (
                  <tr
                    key={seg.id}
                    className="transition-colors hover:bg-slate-800/35"
                  >
                    <td className="px-5 py-4">
                      <span className="rounded-lg border border-cyan-500/20 bg-cyan-500/10 px-2.5 py-1 font-mono text-[11px] font-semibold text-cyan-300">
                        {seg.paper_uuid}
                      </span>
                    </td>
                    <td className="px-5 py-4 font-semibold text-slate-100">{seg.subject}</td>
                    <td className="px-5 py-4 text-slate-300">
                      Question {seg.question_number}
                      <span className="ml-1.5 text-slate-500">({seg.max_marks}m)</span>
                    </td>
                    <td className="px-5 py-4">
                      {hasScore ? (
                        <div className="w-28 space-y-1">
                          <div className="flex items-center justify-between font-semibold text-emerald-300">
                            <span>
                              {seg.ai_suggested_marks} / {seg.max_marks}
                            </span>
                            <span className="text-[10px] text-slate-400">
                              {Math.round(pct)}%
                            </span>
                          </div>
                          <div className="h-1.5 overflow-hidden rounded-full bg-slate-800">
                            <div
                              className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-emerald-400"
                              style={{ width: `${Math.min(100, pct)}%` }}
                            />
                          </div>
                        </div>
                      ) : (
                        <span className="text-slate-500">Not graded</span>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      {seg.ocr_confidence !== null && seg.ocr_confidence !== undefined ? (
                        <span
                          className={`font-semibold ${
                            seg.ocr_confidence >= 60 ? "text-slate-200" : "text-rose-400"
                          }`}
                        >
                          {seg.ocr_confidence}%
                        </span>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${badge.cls}`}
                      >
                        <span className={`h-1.5 w-1.5 rounded-full ${badge.dot}`} />
                        {badge.label}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <button
                        onClick={() => onOpenSegment(seg.id)}
                        className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition-all ${
                          isPending
                            ? "bg-gradient-to-r from-cyan-500 to-blue-600 text-white shadow-md shadow-cyan-500/15 hover:brightness-110"
                            : "border border-slate-700 bg-slate-800/80 text-slate-200 hover:bg-slate-700"
                        }`}
                      >
                        {isPending ? (
                          <>
                            <Play className="h-3.5 w-3.5" />
                            Grade Paper
                          </>
                        ) : (
                          <>
                            <Eye className="h-3.5 w-3.5" />
                            View Report
                          </>
                        )}
                      </button>
                    </td>
                  </tr>
                );
              })}

              {segments.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-6 py-14 text-center text-sm text-slate-400">
                    No submissions match this filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
