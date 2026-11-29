import React, { useState } from "react";
import { FileUp, Loader2, Sparkles, Upload, X } from "lucide-react";
import { api } from "../api";

export default function UploadModal({ onClose, onUploaded, uploadSegment }) {
  const [file, setFile] = useState(null);
  const [subject, setSubject] = useState("");
  const [questionNumber, setQuestionNumber] = useState(1);
  const [maxMarks, setMaxMarks] = useState(10);
  const [questionText, setQuestionText] = useState("");
  const [markingScheme, setMarkingScheme] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [autoFilled, setAutoFilled] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleFileChange = async (e) => {
    const picked = e.target.files?.[0] || null;
    setFile(picked);
    setError("");
    setAutoFilled(false);
    if (!picked) return;

    setAnalyzing(true);
    try {
      const fd = new FormData();
      fd.append("file", picked);
      const inferred = await api.analyzeFile(fd);
      setSubject(inferred.subject || "");
      setQuestionNumber(inferred.question_number || 1);
      setMaxMarks(inferred.max_marks || 10);
      setQuestionText(inferred.question_text || "");
      setMarkingScheme(inferred.marking_scheme || "");
      setAutoFilled(true);
    } catch (err) {
      setError(err.message || "Could not auto-fill from file, you can still submit.");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Please select an answer sheet file (PDF, DOC, DOCX, PNG, JPG, WEBP).");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("subject", subject);
      formData.append("question_number", String(questionNumber));
      formData.append("max_marks", String(maxMarks));
      formData.append("question_text", questionText);
      formData.append("marking_scheme", markingScheme);
      const created = await uploadSegment(formData);
      onUploaded(created);
    } catch (err) {
      setError(err.message || "Upload failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-2xl border border-slate-700/80 bg-[#0d1424] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400">
              <Upload className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-white">Upload Answer Sheet</h2>
              <p className="text-[11px] text-slate-400">
                Fields are automatically extracted from your uploaded paper
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300">
              {error}
            </div>
          )}

          {/* Clean Dropzone File Picker */}
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700 bg-slate-950/70 px-4 py-5 text-center transition-colors hover:border-cyan-500/60 hover:bg-slate-900/60">
            <FileUp className="h-7 w-7 text-cyan-400" />
            <span className="mt-2 text-xs font-semibold text-white">
              {file ? file.name : "Click to select PDF, Word (.doc/.docx), or Image"}
            </span>
            <span className="mt-1 text-[11px] text-slate-400">
              {file
                ? `${(file.size / 1024).toFixed(1)} KB · Click to change file`
                : "Supports scanned sheets and multi-page assignments"}
            </span>
            <input
              type="file"
              accept=".png,.jpg,.jpeg,.webp,.pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              onChange={handleFileChange}
              className="hidden"
            />
          </label>

          {analyzing && (
            <div className="flex items-center gap-2 rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-3.5 py-2 text-xs text-cyan-300">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Extracting document content & auto-filling fields...
            </div>
          )}

          {autoFilled && !analyzing && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2 text-xs font-medium text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              Auto-filled from document — review if needed or submit directly
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Subject</label>
              <input
                placeholder="Auto-detected"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Question No.</label>
              <input
                type="number"
                min={1}
                value={questionNumber}
                onChange={(e) => setQuestionNumber(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Max Marks</label>
              <input
                type="number"
                step="0.5"
                min={1}
                value={maxMarks}
                onChange={(e) => setMaxMarks(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Question Text
            </label>
            <textarea
              rows={2}
              placeholder="Auto-filled from your uploaded paper..."
              value={questionText}
              onChange={(e) => setQuestionText(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Marking Scheme
            </label>
            <textarea
              rows={3}
              placeholder="Auto-generated marking criteria..."
              value={markingScheme}
              onChange={(e) => setMarkingScheme(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || analyzing}
              className="rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2 text-xs font-semibold text-white shadow-lg shadow-cyan-500/20 hover:brightness-110 disabled:opacity-50"
            >
              {submitting ? "Uploading..." : "Add to Queue"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
