import React from 'react';
import {
  Boxes,
  CheckCircle2,
  Download,
  Flame,
  Play,
  RotateCcw,
  Sparkles,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useTaskForgeStore } from '../stores/useTaskForgeStore';

export const Navbar: React.FC = () => {
  const {
    activeTask,
    isVerifying,
    offlineMode,
    setOfflineMode,
    loadDemoData,
    triggerVerification,
    setExportModalOpen,
  } = useTaskForgeStore();

  return (
    <header className="border-b border-slate-800 bg-[#0F172A]/80 backdrop-blur sticky top-0 z-30 px-6 py-3">
      <div className="flex items-center justify-between">
        {/* Brand & Target Standard */}
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-tr from-blue-600 via-indigo-600 to-cyan-400 flex items-center justify-center shadow-lg shadow-blue-500/20 ring-1 ring-white/10">
              <Boxes className="h-5 w-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-lg text-white tracking-tight">TaskForge</span>
                <span className="text-[10px] font-mono uppercase bg-blue-500/10 text-blue-400 px-2 py-0.5 rounded border border-blue-500/20 font-semibold">
                  Track 1
                </span>
              </div>
              <p className="text-xs text-slate-400">Harbor Task Specification v1.4 Factory</p>
            </div>
          </div>

          <div className="hidden lg:flex items-center gap-2 border-l border-slate-800 pl-4 text-xs font-mono text-slate-400">
            <span className="flex items-center gap-1.5 text-emerald-400 bg-emerald-500/10 px-2 py-1 rounded border border-emerald-500/20">
              <CheckCircle2 className="h-3.5 w-3.5" /> Harbor Spec 1.4
            </span>
            <span className="bg-slate-800/60 px-2 py-1 rounded text-slate-300">
              Deterministic-First
            </span>
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-3">
          {/* Offline / Demo Replay Toggle */}
          <button
            onClick={() => setOfflineMode(!offlineMode)}
            className={`flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border transition ${
              offlineMode
                ? 'bg-amber-500/10 text-amber-300 border-amber-500/30'
                : 'bg-slate-800/80 text-slate-300 border-slate-700 hover:bg-slate-700/60'
            }`}
            title="Toggle between Live API and Offline Demo Simulation"
          >
            {offlineMode ? (
              <>
                <WifiOff className="h-3.5 w-3.5 text-amber-400" />
                <span>Offline Replay</span>
              </>
            ) : (
              <>
                <Wifi className="h-3.5 w-3.5 text-emerald-400" />
                <span>Live Mode</span>
              </>
            )}
          </button>

          {/* Seed Demo Button */}
          <button
            onClick={() => loadDemoData()}
            className="flex items-center gap-1.5 text-xs font-medium bg-slate-800/80 hover:bg-slate-700/80 text-slate-200 border border-slate-700 px-3 py-1.5 rounded-lg transition"
          >
            <RotateCcw className="h-3.5 w-3.5 text-blue-400" />
            <span>Seed Demo</span>
          </button>

          {/* Run 4-Gate Verification */}
          <button
            onClick={() => activeTask && triggerVerification(activeTask.task_id)}
            disabled={isVerifying}
            className={`flex items-center gap-1.5 text-xs font-semibold px-4 py-1.5 rounded-lg shadow-md transition ${
              isVerifying
                ? 'bg-blue-600/50 text-blue-200 cursor-not-allowed animate-pulse'
                : 'bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white shadow-blue-500/20'
            }`}
          >
            {isVerifying ? (
              <>
                <Flame className="h-3.5 w-3.5 animate-spin" />
                <span>Verifying 4-Gates...</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" />
                <span>Verify Task</span>
              </>
            )}
          </button>

          {/* Export Harbor Package */}
          <button
            onClick={() => setExportModalOpen(true)}
            className="flex items-center gap-1.5 text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white px-3.5 py-1.5 rounded-lg shadow-md shadow-emerald-500/20 transition"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export Harbor</span>
          </button>
        </div>
      </div>
    </header>
  );
};
