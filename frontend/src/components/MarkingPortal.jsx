import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  ClipboardList,
  Cpu,
  FileScan,
  Loader2,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  XCircle,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import PipelineStepper from "./PipelineStepper";

const AGENT_TABS = [
  { id: "evaluation", label: "Criteria Breakdown", icon: Sparkles },
  { id: "rubric", label: "Grading Rubric", icon: ClipboardList },
  { id: "solution", label: "Model Solution", icon: BookOpen },
  { id: "logs", label: "Execution Logs", icon: Cpu },
];

export default function MarkingPortal({
  detail,
  running,
  onBack,
  onRunPipeline,
  onReset,
}) {
  const [activeTab, setActiveTab] = useState("evaluation");
  const [zoomed, setZoomed] = useState(false);
  const [showOverride, setShowOverride] = useState(false);
  const [ocrOverride, setOcrOverride] = useState("");

  const { segment, ocr, rubric, solution, evaluation, logs, duration_ms } = detail;

  const isFlagged = segment.status === "MANUAL_REVIEW_REQUIRED";
  const isReviewed = segment.status === "PENDING_TEACHER_REVIEW";

  const handleRun = () => {
    onRunPipeline(segment.id, {
      ocr_override: showOverride && ocrOverride.trim() ? ocrOverride.trim() : null,
    });
  };

  return (
    <div className="space-y-5">
      {/* Top Action Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800/80 bg-[#0d1424]/90 px-5 py-3.5 shadow-lg">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700/80 bg-slate-800/80 px-3 py-1.5 font-semibold text-slate-200 transition-colors hover:bg-slate-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Queue
          </button>

          <span className="rounded-lg border border-cyan-500/25 bg-cyan-500/10 px-2.5 py-1 font-mono font-semibold text-cyan-300">
            {segment.paper_uuid}
          </span>
          <span className="font-semibold text-white">{segment.subject}</span>
          <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-slate-300">
            Question {segment.question_number} · {segment.max_marks} Marks
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
            <ShieldCheck className="h-3 w-3" />
            Anonymous
          </span>
        </div>

        <div className="flex items-center gap-2.5">
          {segment.status !== "PENDING_AI" && (
            <button
              onClick={() => onReset(segment.id)}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
          )}
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-emerald-500/20 transition-all hover:brightness-110 disabled:opacity-50"
          >
            {running ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Evaluating Paper...
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" />
                {segment.status === "PENDING_AI" ? "Run AI Evaluation" : "Re-Evaluate"}
              </>
            )}
          </button>
        </div>
      </div>

      {/* Stepper */}
      <PipelineStepper logs={logs} running={running} status={segment.status} />

      {/* Split Workspace */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* LEFT: Scanned Sheet + OCR Transcription */}
        <div className="space-y-4 rounded-2xl border border-slate-800/80 bg-[#0d1424]/90 p-5 shadow-xl lg:col-span-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400">
                <FileScan className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-white">Submitted Answer Sheet</h3>
                <p className="text-[11px] text-slate-400">Scanned script & OCR transcription</p>
              </div>
            </div>
            <button
              onClick={() => setZoomed((z) => !z)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-[11px] font-medium text-slate-300 hover:bg-slate-700"
            >
              {zoomed ? <ZoomOut className="h-3.5 w-3.5" /> : <ZoomIn className="h-3.5 w-3.5" />}
              {zoomed ? "Fit" : "Zoom"}
            </button>
          </div>

          <div className="max-h-[400px] overflow-auto rounded-xl border border-slate-800 bg-slate-950 p-2.5">
            <img
              src={segment.image_url}
              alt={`Scanned answer segment ${segment.paper_uuid}`}
              className={`mx-auto rounded-lg transition-transform duration-200 ${
                zoomed ? "scale-125 cursor-zoom-out" : "w-full cursor-zoom-in"
              }`}
              onClick={() => setZoomed((z) => !z)}
            />
          </div>

          {/* OCR Output Box */}
          <div className="space-y-2.5 rounded-xl border border-slate-800/80 bg-slate-950/70 p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-cyan-300">Extracted Text (OCR)</span>
              {ocr ? (
                <div className="flex items-center gap-2">
                  <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full ${
                        ocr.is_readable ? "bg-emerald-400" : "bg-rose-400"
                      }`}
                      style={{ width: `${ocr.confidence}%` }}
                    />
                  </div>
                  <span
                    className={`text-[11px] font-semibold ${
                      ocr.is_readable ? "text-emerald-300" : "text-rose-300"
                    }`}
                  >
                    {ocr.confidence}%
                  </span>
                </div>
              ) : (
                <span className="text-[11px] text-slate-500">Pending scan</span>
              )}
            </div>

            <div className="max-h-40 overflow-y-auto text-xs leading-relaxed text-slate-200">
              {ocr ? (
                <p className="whitespace-pre-wrap">"{ocr.extracted_text}"</p>
              ) : (
                <p className="text-slate-500">
                  Click <strong>Run AI Evaluation</strong> to transcribe and grade this paper.
                </p>
              )}
            </div>

            {ocr?.flags?.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {ocr.flags.map((flag, idx) => (
                  <span
                    key={idx}
                    className="rounded-md border border-slate-700/80 bg-slate-900 px-2 py-0.5 text-[10px] text-slate-300"
                  >
                    {flag}
                  </span>
                ))}
              </div>
            )}

            <div className="border-t border-slate-800/80 pt-2">
              <button
                type="button"
                onClick={() => setShowOverride((s) => !s)}
                className="text-[11px] font-medium text-cyan-400 hover:underline"
              >
                {showOverride
                  ? "Hide custom answer tester"
                  : "Test grading with custom answer text"}
              </button>
              {showOverride && (
                <textarea
                  rows={3}
                  value={ocrOverride}
                  onChange={(e) => setOcrOverride(e.target.value)}
                  placeholder="Paste any custom student answer here and click Run AI Evaluation..."
                  className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-900 p-2.5 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
                />
              )}
            </div>
          </div>
        </div>

        {/* RIGHT: AI Assessment Results */}
        <div className="space-y-4 rounded-2xl border border-slate-800/80 bg-[#0d1424]/90 p-5 shadow-xl lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-white">AI Evaluation & Breakdown</h3>
                <p className="text-[11px] text-slate-400">
                  Rubric analysis, ideal solution & criterion-level scoring
                </p>
              </div>
            </div>
            {duration_ms && (
              <span className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-[11px] text-slate-300">
                {(duration_ms / 1000).toFixed(2)}s ·{" "}
                <strong className="text-cyan-300">
                  {segment.execution_mode === "gemini" ? "Gemini Live AI" : "Offline Engine"}
                </strong>
              </span>
            )}
          </div>

          {/* Question & Marking Scheme Card */}
          <div className="rounded-xl border border-slate-800/80 bg-slate-950/70 p-4">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Question Prompt
            </div>
            <p className="mt-1 text-sm font-medium text-slate-100">
              Q{segment.question_number}. {segment.question_text}
            </p>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              <span className="font-semibold text-slate-300">Scheme:</span>{" "}
              {segment.marking_scheme}
            </p>
          </div>

          {isFlagged ? (
            <div className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-5">
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
                <div>
                  <h4 className="text-sm font-semibold text-amber-200">
                    Unreadable Sheet Detected — Manual Review Required
                  </h4>
                  <p className="mt-1 text-xs leading-relaxed text-amber-100/80">
                    OCR legibility confidence ({ocr?.confidence}%) fell below the 60% threshold.
                    Automated grading was paused so an examiner can inspect this paper manually.
                  </p>
                </div>
              </div>
            </div>
          ) : !evaluation ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700/80 bg-slate-950/40 px-6 py-16 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-cyan-500/10 text-cyan-400">
                <Sparkles className="h-6 w-6" />
              </div>
              <h4 className="mt-3 text-sm font-semibold text-white">Ready to Grade</h4>
              <p className="mt-1 max-w-sm text-xs leading-relaxed text-slate-400">
                Click <strong className="text-emerald-300">Run AI Evaluation</strong> above to
                transcribe the answer, generate the model rubric, and assign criterion-level marks.
              </p>
            </div>
          ) : (
            <>
              {/* Score Hero + Summary */}
              <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-12">
                <div className="flex flex-col justify-between rounded-2xl border border-emerald-500/35 bg-gradient-to-br from-emerald-500/10 to-slate-950 p-4 sm:col-span-4">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
                    Suggested Score
                  </span>
                  <div className="my-2 flex items-baseline gap-1.5">
                    <span className="text-4xl font-extrabold tracking-tight text-white">
                      {evaluation.total_marks}
                    </span>
                    <span className="text-lg font-medium text-slate-400">
                      / {evaluation.max_marks}
                    </span>
                  </div>
                  <div className="space-y-1">
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-emerald-400"
                        style={{ width: `${evaluation.percentage}%` }}
                      />
                    </div>
                    <div className="flex justify-between text-[11px] text-slate-400">
                      <span>{evaluation.percentage}%</span>
                      <span>Confidence {evaluation.confidence}%</span>
                    </div>
                  </div>
                </div>

                <div className="flex flex-col justify-between rounded-2xl border border-slate-800/80 bg-slate-950/70 p-4 sm:col-span-8">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-cyan-300">
                      Evaluation Summary
                    </span>
                    {isReviewed && (
                      <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                        Saved · Pending Teacher Review
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-200">
                    {evaluation.overall_justification}
                  </p>
                </div>
              </div>

              {/* Pill Tabs */}
              <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-800/80 bg-slate-950/80 p-1.5">
                {AGENT_TABS.map((tab) => {
                  const Icon = tab.icon;
                  const active = activeTab === tab.id;
                  return (
                    <button
                      key={tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-all ${
                        active
                          ? "bg-slate-800 text-cyan-300 shadow-sm"
                          : "text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      <span className="whitespace-nowrap">{tab.label}</span>
                    </button>
                  );
                })}
              </div>

              {/* Tab Content */}
              {activeTab === "evaluation" && (
                <div className="space-y-2.5">
                  {evaluation.criteria_evaluations.map((item) => {
                    const isMet = item.status === "met";
                    const isPartial = item.status === "partial";
                    const pct = item.max_marks ? (item.marks_awarded / item.max_marks) * 100 : 0;
                    return (
                      <div
                        key={item.criterion_id}
                        className="rounded-xl border border-slate-800/80 bg-slate-950/70 p-3.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            {isMet ? (
                              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                            ) : isPartial ? (
                              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
                            ) : (
                              <XCircle className="h-4 w-4 shrink-0 text-rose-400" />
                            )}
                            <span className="text-xs font-semibold text-white">
                              {item.criterion_id}. {item.title}
                            </span>
                          </div>
                          <span
                            className={`rounded-lg px-2.5 py-0.5 text-xs font-bold ${
                              isMet
                                ? "bg-emerald-500/15 text-emerald-300"
                                : isPartial
                                  ? "bg-amber-500/15 text-amber-300"
                                  : "bg-rose-500/15 text-rose-300"
                            }`}
                          >
                            {item.marks_awarded} / {item.max_marks}
                          </span>
                        </div>
                        <div className="mt-2 h-1 overflow-hidden rounded-full bg-slate-800">
                          <div
                            className={`h-full rounded-full ${
                              isMet
                                ? "bg-emerald-400"
                                : isPartial
                                  ? "bg-amber-400"
                                  : "bg-rose-500/40"
                            }`}
                            style={{ width: `${Math.min(100, pct)}%` }}
                          />
                        </div>
                        <p className="mt-2 text-xs text-slate-400">{item.feedback}</p>
                      </div>
                    );
                  })}
                </div>
              )}

              {activeTab === "rubric" && rubric && (
                <div className="space-y-2.5">
                  {rubric.criteria.map((c) => (
                    <div
                      key={c.id}
                      className="rounded-xl border border-slate-800/80 bg-slate-950/70 p-3.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-cyan-300">
                          {c.id}: {c.title}
                        </span>
                        <span className="rounded-lg bg-slate-800 px-2.5 py-0.5 text-xs font-semibold text-slate-200">
                          {c.max_marks} marks
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-300">{c.description}</p>
                      {c.keywords?.length > 0 && (
                        <div className="mt-2.5 flex flex-wrap gap-1.5">
                          {c.keywords.map((kw) => (
                            <span
                              key={kw}
                              className="rounded-md border border-slate-800 bg-slate-900 px-2 py-0.5 text-[10px] text-slate-300"
                            >
                              {kw}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {activeTab === "solution" && solution && (
                <div className="space-y-3.5 rounded-xl border border-slate-800/80 bg-slate-950/70 p-4">
                  <div>
                    <div className="text-xs font-semibold text-cyan-300">
                      Reference Model Solution
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-200">
                      {solution.model_answer}
                    </p>
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-emerald-300">Key Marking Points</div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-300">
                      {solution.key_points.map((pt, i) => (
                        <li key={i}>{pt}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {activeTab === "logs" && (
                <div className="space-y-2">
                  {logs.map((log, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-slate-950/70 px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-cyan-300">{log.step_name}:</span>{" "}
                        <span className="text-slate-300">{log.message}</span>
                      </div>
                      <span className="ml-3 shrink-0 font-mono text-[11px] text-slate-400">
                        {log.duration_ms}ms
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
