import React from 'react';
import {
  Code2,
  FileCode,
  GitBranch,
  Layers,
  Sparkles,
  Zap,
} from 'lucide-react';
import { useTaskForgeStore } from '../stores/useTaskForgeStore';

export const CandidateQueue: React.FC = () => {
  const { tasks, activeTaskId, selectTask } = useTaskForgeStore();

  return (
    <aside className="w-80 flex-shrink-0 border-r border-slate-800 bg-[#0B0F19] flex flex-col h-[calc(100vh-61px)]">
      {/* Header */}
      <div className="p-4 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-blue-400" />
          <h2 className="text-sm font-semibold text-slate-200">Candidate Queue</h2>
        </div>
        <span className="text-[11px] font-mono px-2 py-0.5 bg-slate-800 text-slate-400 rounded-full">
          {tasks.length} mined
        </span>
      </div>

      {/* Task List */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
        {tasks.map((task) => {
          const isSelected = task.task_id === activeTaskId;
          const isTrackA = task.track === 'track_a_git_time_travel';

          return (
            <div
              key={task.task_id}
              onClick={() => selectTask(task.task_id)}
              className={`p-3.5 rounded-xl border transition-all cursor-pointer relative ${
                isSelected
                  ? 'bg-slate-800/80 border-blue-500/50 shadow-lg shadow-blue-500/5 ring-1 ring-blue-500/30'
                  : 'bg-slate-900/60 border-slate-800/80 hover:bg-slate-800/50 hover:border-slate-700'
              }`}
            >
              {/* Top Badges */}
              <div className="flex items-center justify-between mb-2">
                <span
                  className={`text-[10px] font-mono font-semibold px-2 py-0.5 rounded-full flex items-center gap-1 ${
                    isTrackA
                      ? 'bg-purple-500/10 text-purple-300 border border-purple-500/20'
                      : 'bg-cyan-500/10 text-cyan-300 border border-cyan-500/20'
                  }`}
                >
                  {isTrackA ? (
                    <>
                      <GitBranch className="h-3 w-3" /> Track A: Git
                    </>
                  ) : (
                    <>
                      <Zap className="h-3 w-3" /> Track B: AST Seam
                    </>
                  )}
                </span>

                <span className="text-[10px] font-mono uppercase bg-slate-800 text-slate-400 px-1.5 py-0.5 rounded">
                  {task.language}
                </span>
              </div>

              {/* Title & Description */}
              <h3 className="text-xs font-medium text-slate-200 line-clamp-1 mb-1">
                {task.title}
              </h3>
              <p className="text-[11px] text-slate-400 line-clamp-2 leading-relaxed mb-3">
                {task.description}
              </p>

              {/* Bottom Meta */}
              <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 pt-2 border-t border-slate-800/60">
                <span className="flex items-center gap-1">
                  <FileCode className="h-3 w-3 text-slate-400" />
                  {task.affected_files.length} files
                </span>

                <span className="text-slate-400 font-semibold truncate max-w-[100px]">
                  {task.base_commit}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </aside>
  );
};
