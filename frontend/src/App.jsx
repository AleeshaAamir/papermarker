import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, ShieldCheck, Sparkles, X } from "lucide-react";
import { api } from "./api";
import MarkingPortal from "./components/MarkingPortal";
import QueueView from "./components/QueueView";
import UploadModal from "./components/UploadModal";

export default function App() {
  const [health, setHealth] = useState(null);
  const [segments, setSegments] = useState([]);
  const [stats, setStats] = useState({});
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [running, setRunning] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [errorBanner, setErrorBanner] = useState("");

  const loadHealth = useCallback(async () => {
    try {
      const h = await api.getHealth();
      setHealth(h);
    } catch {
      setErrorBanner("Backend API unreachable. Start FastAPI on port 8000.");
    }
  }, []);

  const loadSegments = useCallback(
    async (filter = statusFilter) => {
      try {
        const data = await api.getSegments(filter);
        setSegments(data.segments || []);
        setStats(data.stats || {});
        setErrorBanner("");
      } catch (err) {
        setErrorBanner(err.message || "Failed to load segments.");
      }
    },
    [statusFilter]
  );

  useEffect(() => {
    loadHealth();
    loadSegments("ALL");
  }, [loadHealth, loadSegments]);

  const handleFilterChange = (next) => {
    setStatusFilter(next);
    loadSegments(next);
  };

  const handleOpenSegment = async (id) => {
    try {
      const detail = await api.getSegmentDetail(id);
      setSelectedDetail(detail);
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  const handleRunPipeline = async (id, payload) => {
    setRunning(true);
    setErrorBanner("");
    try {
      const updated = await api.evaluateSegment(id, payload);
      setSelectedDetail(updated);
      await loadSegments(statusFilter);
    } catch (err) {
      setErrorBanner(err.message || "AI Pipeline failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleResetSegment = async (id) => {
    setRunning(true);
    try {
      const updated = await api.resetSegment(id);
      setSelectedDetail(updated);
      await loadSegments(statusFilter);
    } catch (err) {
      setErrorBanner(err.message);
    } finally {
      setRunning(false);
    }
  };

  const handleUploaded = async (created) => {
    setShowUpload(false);
    await loadSegments(statusFilter);
    setSelectedDetail(created);
  };

  const handleSaveApiKey = async (e) => {
    e.preventDefault();
    try {
      await api.updateApiKey(apiKeyInput);
      await loadHealth();
      setShowKeyModal(false);
      setApiKeyInput("");
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#070b14] text-slate-100">
      {/* Subtle ambient background glows */}
      <div className="pointer-events-none fixed inset-0 -z-0 overflow-hidden">
        <div className="absolute -left-40 -top-40 h-96 w-96 rounded-full bg-cyan-500/10 blur-3xl" />
        <div className="absolute -right-40 top-20 h-96 w-96 rounded-full bg-indigo-500/10 blur-3xl" />
      </div>

      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#0b1120]/85 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <button
            onClick={() => setSelectedDetail(null)}
            className="flex items-center gap-3 text-left transition-opacity hover:opacity-90"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-blue-500 to-indigo-600 shadow-lg shadow-cyan-500/20">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight text-white">
                Paper Marker
              </div>
              <p className="text-xs text-slate-400">
                Intelligent Exam Evaluation Studio
              </p>
            </div>
          </button>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowKeyModal(true)}
              className="inline-flex items-center gap-2 rounded-full border border-slate-700/80 bg-slate-900/90 px-3.5 py-1.5 text-xs font-medium text-slate-200 shadow-sm transition-all hover:border-cyan-500/50 hover:bg-slate-800"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.gemini_configured
                    ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                    : "bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.7)]"
                }`}
              />
              <KeyRound className="h-3.5 w-3.5 text-slate-400" />
              <span>
                {health?.gemini_configured ? "Gemini Live AI" : "Offline Mode · Add API Key"}
              </span>
            </button>

            <div className="hidden items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 sm:flex">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>Anonymous Grading</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="relative z-10 mx-auto max-w-7xl px-6 py-7">
        {errorBanner && (
          <div className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200 backdrop-blur">
            {errorBanner}
          </div>
        )}

        {selectedDetail ? (
          <MarkingPortal
            detail={selectedDetail}
            running={running}
            onBack={() => setSelectedDetail(null)}
            onRunPipeline={handleRunPipeline}
            onReset={handleResetSegment}
          />
        ) : (
          <QueueView
            segments={segments}
            stats={stats}
            statusFilter={statusFilter}
            onFilterChange={handleFilterChange}
            onOpenSegment={handleOpenSegment}
            onOpenUpload={() => setShowUpload(true)}
          />
        )}
      </main>

      {showUpload && (
        <UploadModal
          onClose={() => setShowUpload(false)}
          onUploaded={handleUploaded}
          uploadSegment={api.uploadSegment}
        />
      )}

      {showKeyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-700/80 bg-[#0d1424] p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-cyan-400" />
                <h3 className="text-sm font-semibold text-white">Configure Gemini API Key</h3>
              </div>
              <button
                onClick={() => setShowKeyModal(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-2.5 text-xs leading-relaxed text-slate-400">
              Paste a free key from Google AI Studio (<code className="text-cyan-300">aistudio.google.com</code>)
              to enable live Vision handwriting OCR and Gemini multi-agent evaluation.
            </p>
            <form onSubmit={handleSaveApiKey} className="mt-4 space-y-4">
              <input
                type="password"
                placeholder="AIza..."
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowKeyModal(false)}
                  className="rounded-xl border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-cyan-500/20 hover:brightness-110"
                >
                  Save Key
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
