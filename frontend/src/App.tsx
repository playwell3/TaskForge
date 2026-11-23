import React, { useEffect, useState } from 'react';
import { useTaskForgeStore } from './stores/useTaskForgeStore';
import { Navbar } from './components/Navbar';
import { CandidateQueue } from './components/CandidateQueue';
import { GateExecutionViewer } from './components/GateExecutionViewer';
import { MutantMatrix } from './components/MutantMatrix';
import { AmbiguityReport } from './components/AmbiguityReport';
import { DiffViewer } from './components/DiffViewer';
import { TaskExportModal } from './components/TaskExportModal';
import { Download, Flame, Layers, Play, Shield, Sparkles, FileCode } from 'lucide-react';

export const App: React.FC = () => {
  const {
    tasks,
    activeTask,
    isVerifying,
    loadDemoData,
    triggerVerification,
    setExportModalOpen,
  } = useTaskForgeStore();

  const [activeBottomTab, setActiveBottomTab] = useState<'mutants' | 'ambiguity' | 'artifacts'>('mutants');

  // Load demo tasks on startup if empty
  useEffect(() => {
    if (tasks.length === 0) {
      loadDemoData();
    }
  }, [tasks.length, loadDemoData]);

  return (
    <div className="min-h-screen bg-[#070A12] text-slate-100 flex flex-col font-sans">
      {/* Top Navigation */}
      <Navbar />

      {/* Main Container */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar: Candidate Queue */}
        <CandidateQueue />

        {/* Center / Right Main Telemetry Console */}
        <main className="flex-1 overflow-y-auto p-6 space-y-6">
          {activeTask ? (
            <>
              {/* Task Header Card */}
              <div className="bg-[#111827] border border-slate-800 rounded-xl p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-1.5 max-w-2xl">
                  <div className="flex items-center space-x-2.5">
                    <span
                      className={`text-[10px] font-mono uppercase font-bold px-2 py-0.5 rounded border ${
                        activeTask.track === 'track_a_git_time_travel'
                          ? 'bg-purple-950/80 text-purple-300 border-purple-800/60'
                          : 'bg-cyan-950/80 text-cyan-300 border-cyan-800/60'
                      }`}
                    >
                      {activeTask.track === 'track_a_git_time_travel' ? 'Track A: Time-Travel Git' : 'Track B: AST Frontier Seam'}
                    </span>
                    <span className="text-xs font-mono text-slate-400">
                      ID: <span className="text-slate-200 font-semibold">{activeTask.task_id}</span>
                    </span>
                    <span className="text-xs font-mono text-slate-500">
                      Base: <span className="text-slate-300">{activeTask.base_commit}</span>
                    </span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      {activeTask.difficulty}
                    </span>
                  </div>
                  <h2 className="text-lg font-bold text-slate-100 tracking-tight">{activeTask.title}</h2>
                  <p className="text-xs text-slate-400 leading-relaxed">{activeTask.description}</p>
                </div>

                {/* Primary Action Buttons */}
                <div className="flex items-center space-x-3">
                  <button
                    onClick={() => triggerVerification(activeTask.task_id)}
                    disabled={isVerifying}
                    className={`flex items-center space-x-2 px-4 py-2.5 rounded-lg text-xs font-bold transition-all shadow-lg ${
                      isVerifying
                        ? 'bg-blue-600/40 text-blue-200 cursor-not-allowed border border-blue-500/30 animate-pulse'
                        : 'bg-gradient-to-r from-blue-600 via-indigo-600 to-cyan-500 hover:from-blue-500 hover:to-cyan-400 text-white shadow-blue-500/20 active:scale-95'
                    }`}
                  >
                    {isVerifying ? (
                      <>
                        <Flame className="w-4 h-4 animate-spin" />
                        <span>Verifying 4-Gates...</span>
                      </>
                    ) : (
                      <>
                        <Play className="w-4 h-4 fill-current" />
                        <span>Run 4-Gate Verifier</span>
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => setExportModalOpen(true)}
                    className="flex items-center space-x-2 px-4 py-2.5 rounded-lg text-xs font-bold bg-slate-800 hover:bg-slate-700 text-cyan-300 border border-slate-700/80 shadow-md transition-colors"
                  >
                    <Download className="w-4 h-4 text-cyan-400" />
                    <span>Export Harbor Task</span>
                  </button>
                </div>
              </div>

              {/* 4-Gate State Machine Visualizer */}
              <GateExecutionViewer />

              {/* Bottom Inspection Area: Mutants, Ambiguity & Package Artifacts */}
              <div className="space-y-3">
                {/* Tab Switcher */}
                <div className="flex items-center space-x-2 border-b border-slate-800 pb-2">
                  <button
                    onClick={() => setActiveBottomTab('mutants')}
                    className={`flex items-center space-x-2 px-3 py-1.5 rounded-lg text-xs font-mono transition-colors ${
                      activeBottomTab === 'mutants'
                        ? 'bg-purple-950/60 border border-purple-700/60 text-purple-300 font-bold'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Shield className="w-4 h-4" />
                    <span>AST Mutant Matrix (Gate 4)</span>
                  </button>

                  <button
                    onClick={() => setActiveBottomTab('ambiguity')}
                    className={`flex items-center space-x-2 px-3 py-1.5 rounded-lg text-xs font-mono transition-colors ${
                      activeBottomTab === 'ambiguity'
                        ? 'bg-teal-950/60 border border-teal-700/60 text-teal-300 font-bold'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Sparkles className="w-4 h-4" />
                    <span>Ambiguity Linter Audit</span>
                  </button>

                  <button
                    onClick={() => setActiveBottomTab('artifacts')}
                    className={`flex items-center space-x-2 px-3 py-1.5 rounded-lg text-xs font-mono transition-colors ${
                      activeBottomTab === 'artifacts'
                        ? 'bg-cyan-950/60 border border-cyan-700/60 text-cyan-300 font-bold'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <FileCode className="w-4 h-4" />
                    <span>Harbor Task Artifacts & Diff</span>
                  </button>
                </div>

                {/* Tab Content */}
                {activeBottomTab === 'mutants' && <MutantMatrix />}
                {activeBottomTab === 'ambiguity' && <AmbiguityReport />}
                {activeBottomTab === 'artifacts' && <DiffViewer />}
              </div>
            </>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center p-12 bg-slate-900/40 border border-slate-800/80 rounded-xl text-center text-slate-500">
              <Layers className="w-12 h-12 mb-3 opacity-30 text-slate-400" />
              <h3 className="text-base font-semibold text-slate-300">No Task Selected</h3>
              <p className="text-xs text-slate-500 mt-1 max-w-sm">
                Select a candidate task from the repository queue on the left or click "Seed Demo" in the top bar to inspect precomputed benchmarks.
              </p>
            </div>
          )}
        </main>
      </div>

      {/* Harbor Export Dialog */}
      <TaskExportModal />
    </div>
  );
};

export default App;
