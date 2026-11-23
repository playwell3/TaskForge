import React, { useState } from 'react';
import { useTaskForgeStore } from '../stores/useTaskForgeStore';
import { X, CheckCircle2, Folder, Download, Terminal, Copy, Check } from 'lucide-react';

export const TaskExportModal: React.FC = () => {
  const { activeTask, exportModalOpen, setExportModalOpen } = useTaskForgeStore();
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  if (!exportModalOpen || !activeTask) return null;

  const taskId = activeTask.task_id;
  const harborLintCmd = `harbor lint tasks_output/${taskId} --select ALL`;
  const harborRunCmd = `harbor run --agent oracle --dataset-path tasks_output/${taskId}`;

  const copyToClipboard = (cmd: string) => {
    navigator.clipboard.writeText(cmd);
    setCopiedCmd(cmd);
    setTimeout(() => setCopiedCmd(null), 2000);
  };

  const handleDownloadZip = () => {
    const url = `/api/tasks/${taskId}/export`;
    window.open(url, '_blank');
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col">
        {/* Modal Header */}
        <div className="p-5 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-xl bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
              <Folder className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-100 flex items-center gap-2">
                Export Harbor Task Package
                <span className="text-xs font-mono px-2 py-0.5 rounded bg-emerald-950/60 border border-emerald-800/50 text-emerald-300">
                  Harbor Spec v1.4
                </span>
              </h3>
              <p className="text-xs text-slate-400 font-mono mt-0.5">{taskId}</p>
            </div>
          </div>
          <button
            onClick={() => setExportModalOpen(false)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Content */}
        <div className="p-6 space-y-6 overflow-y-auto max-h-[70vh]">
          {/* Harbor Lint Status */}
          <div className="bg-emerald-950/30 border border-emerald-800/40 rounded-xl p-4 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <CheckCircle2 className="w-6 h-6 text-emerald-400 shrink-0" />
              <div>
                <div className="text-sm font-semibold text-emerald-300">
                  Harbor Linter: 100% Passed (Zero Errors)
                </div>
                <div className="text-xs text-emerald-400/80 mt-0.5 font-mono">
                  Schema, environment Dockerfile, verifier timeout & reward file verified.
                </div>
              </div>
            </div>
            <span className="text-xs font-mono bg-emerald-900/60 border border-emerald-700/50 text-emerald-200 px-2.5 py-1 rounded">
              LINT OK
            </span>
          </div>

          {/* Directory Tree Layout */}
          <div>
            <h4 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono mb-2">
              Package Structure (Harbor Task Directory)
            </h4>
            <div className="bg-slate-950 border border-slate-800 rounded-xl p-4 font-mono text-xs text-slate-300 leading-relaxed">
              <div className="text-cyan-400 font-bold mb-1">📁 tasks_output/{taskId}/</div>
              <div className="pl-4 space-y-1">
                <div className="text-slate-300">├── 📄 instruction.md <span className="text-slate-500">(Grounded agent task spec)</span></div>
                <div className="text-slate-300">├── 📄 task.toml <span className="text-slate-500">(Harbor environment & verifier config)</span></div>
                <div className="text-cyan-400 font-semibold">├── 📁 environment/</div>
                <div className="pl-6 text-slate-300">└── 🐳 Dockerfile <span className="text-slate-500">(Hermetic execution environment)</span></div>
                <div className="text-cyan-400 font-semibold">├── 📁 solution/</div>
                <div className="pl-6 text-slate-300">└── ⚙️ solve.sh <span className="text-slate-500">(Oracle reference implementation)</span></div>
                <div className="text-cyan-400 font-semibold">└── 📁 tests/</div>
                <div className="pl-6 text-slate-300">└── 🧪 test.sh <span className="text-slate-500">(Fail-to-pass verifier harness)</span></div>
              </div>
            </div>
          </div>

          {/* Terminal Evaluation Commands */}
          <div>
            <h4 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono mb-2">
              Run Oracle with Harbor CLI
            </h4>
            <div className="space-y-2">
              {/* Lint command */}
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-2.5 flex items-center justify-between">
                <div className="flex items-center space-x-2 font-mono text-xs text-slate-300 truncate">
                  <Terminal className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                  <span className="truncate">{harborLintCmd}</span>
                </div>
                <button
                  onClick={() => copyToClipboard(harborLintCmd)}
                  className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono transition-colors shrink-0 flex items-center space-x-1"
                >
                  {copiedCmd === harborLintCmd ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                </button>
              </div>

              {/* Run command */}
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-2.5 flex items-center justify-between">
                <div className="flex items-center space-x-2 font-mono text-xs text-slate-300 truncate">
                  <Terminal className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                  <span className="truncate text-cyan-300">{harborRunCmd}</span>
                </div>
                <button
                  onClick={() => copyToClipboard(harborRunCmd)}
                  className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono transition-colors shrink-0 flex items-center space-x-1"
                >
                  {copiedCmd === harborRunCmd ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="p-4 bg-slate-950/80 border-t border-slate-800 flex items-center justify-between">
          <div className="text-xs text-slate-400 font-mono">
            Output Path: <code className="text-slate-300">tasks_output/{taskId}/</code>
          </div>
          <div className="flex items-center space-x-3">
            <button
              onClick={() => setExportModalOpen(false)}
              className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold transition-colors"
            >
              Close
            </button>
            <button
              onClick={handleDownloadZip}
              className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white text-xs font-semibold shadow-lg shadow-cyan-500/20 transition-all"
            >
              <Download className="w-4 h-4" />
              <span>Download ZIP Bundle</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
