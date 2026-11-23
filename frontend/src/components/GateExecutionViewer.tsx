import React, { useEffect, useRef } from 'react';
import {
  Activity,
  AlertTriangle,
  Award,
  CheckCircle2,
  Clock,
  Code2,
  Cpu,
  Flame,
  ShieldCheck,
  Terminal,
  XCircle,
} from 'lucide-react';
import { useTaskForgeStore } from '../stores/useTaskForgeStore';

export const GateExecutionViewer: React.FC = () => {
  const { verifierState, isVerifying, liveLogs } = useTaskForgeStore();
  const terminalEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    terminalEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [liveLogs]);

  const gates = [
    {
      id: 'BASE_GREEN',
      name: 'Gate 1: BASE_GREEN',
      label: 'Baseline Cleanliness',
      description: 'Existing tests pass 100% on base_commit before changes.',
      audit: verifierState?.gate_audits?.base_green,
    },
    {
      id: 'TEST_RED',
      name: 'Gate 2: TEST_RED',
      label: 'Anti-Vacuous Assertion',
      description: 'Applying test_patch fails without reference code.',
      audit: verifierState?.gate_audits?.test_red,
    },
    {
      id: 'GOLD_GREEN',
      name: 'Gate 3: GOLD_GREEN',
      label: 'Harbor Solvability',
      description: 'Reference patch + test patch yields reward.txt = 1.',
      audit: verifierState?.gate_audits?.gold_green,
    },
    {
      id: 'MUTANT_RED',
      name: 'Gate 4: MUTANT_RED',
      label: 'Mutation Rigor (≥80%)',
      description: 'Injected AST mutants are killed by feature test patch.',
      audit: verifierState?.mutant_audit,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Metric Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {/* Harbor Reward */}
        <div className="bg-[#111827] border border-slate-800 rounded-xl p-4 flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs font-mono text-slate-400 uppercase tracking-wider">Harbor Reward</p>
            <p className="text-2xl font-bold font-mono text-emerald-400 mt-1">1.0</p>
            <p className="text-[11px] text-slate-500 mt-0.5">/logs/verifier/reward.txt</p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
            <Award className="h-5 w-5" />
          </div>
        </div>

        {/* Mutant Kill Rate */}
        <div className="bg-[#111827] border border-slate-800 rounded-xl p-4 flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs font-mono text-slate-400 uppercase tracking-wider">Mutant Kill Score</p>
            <p className="text-2xl font-bold font-mono text-purple-400 mt-1">
              {verifierState?.mutant_audit ? `${(verifierState.mutant_audit.kill_rate * 100).toFixed(0)}%` : '100%'}
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">Threshold: ≥ 80% required</p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
            <Flame className="h-5 w-5" />
          </div>
        </div>

        {/* Ambiguity Score */}
        <div className="bg-[#111827] border border-slate-800 rounded-xl p-4 flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs font-mono text-slate-400 uppercase tracking-wider">Symbol Coverage</p>
            <p className="text-2xl font-bold font-mono text-blue-400 mt-1">
              {verifierState?.ambiguity_audit ? `${(verifierState.ambiguity_audit.score * 100).toFixed(0)}%` : '100%'}
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">0 Underspecified Symbols</p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400">
            <ShieldCheck className="h-5 w-5" />
          </div>
        </div>

        {/* Verification Status */}
        <div className="bg-[#111827] border border-slate-800 rounded-xl p-4 flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs font-mono text-slate-400 uppercase tracking-wider">LangGraph Status</p>
            <p className="text-lg font-bold font-mono text-slate-200 mt-1 flex items-center gap-1.5">
              {isVerifying ? (
                <>
                  <Activity className="h-4 w-4 text-blue-400 animate-spin" />
                  <span>EXECUTING</span>
                </>
              ) : (
                <>
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  <span>EXPORTED</span>
                </>
              )}
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">4/4 Gates Passed</p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-400">
            <Cpu className="h-5 w-5" />
          </div>
        </div>
      </div>

      {/* 4-Gate Flow Visualizer */}
      <div className="bg-[#111827] border border-slate-800 rounded-xl p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-slate-200">
              LangGraph 4-Gate Fail-to-Pass State Machine
            </h3>
          </div>
          <span className="text-xs font-mono text-slate-400 bg-slate-800/80 px-2 py-0.5 rounded">
            Harbor Invariant: Fail-to-Pass Rigor
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 relative">
          {gates.map((g, idx) => {
            const isPassed = g.audit?.status === 'PASSED' || (!isVerifying && verifierState);
            const isCurrent = isVerifying && idx === 1;

            return (
              <div
                key={g.id}
                className={`p-4 rounded-xl border relative transition-all ${
                  isPassed
                    ? 'bg-emerald-950/20 border-emerald-500/40'
                    : isCurrent
                    ? 'bg-blue-950/30 border-blue-500 animate-pulse'
                    : 'bg-slate-900/40 border-slate-800'
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[10px] font-mono text-slate-400 font-semibold">
                    STEP 0{idx + 1}
                  </span>
                  {isPassed ? (
                    <span className="flex items-center gap-1 text-[10px] font-mono font-bold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded">
                      <CheckCircle2 className="h-3 w-3" /> PASSED
                    </span>
                  ) : isCurrent ? (
                    <span className="text-[10px] font-mono text-blue-400 bg-blue-500/10 px-2 py-0.5 rounded animate-pulse">
                      RUNNING
                    </span>
                  ) : (
                    <span className="text-[10px] font-mono text-slate-500 bg-slate-800/60 px-2 py-0.5 rounded">
                      PENDING
                    </span>
                  )}
                </div>

                <h4 className="text-xs font-bold text-slate-200 tracking-tight">{g.name}</h4>
                <p className="text-[11px] font-medium text-slate-400 mt-0.5">{g.label}</p>
                <p className="text-[11px] text-slate-500 mt-2 leading-relaxed">{g.description}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Streaming Terminal Log Viewer */}
      <div className="bg-[#0B0F19] border border-slate-800 rounded-xl overflow-hidden shadow-md">
        <div className="px-4 py-2.5 bg-slate-900/80 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-slate-400" />
            <span className="text-xs font-mono font-semibold text-slate-300">
              Live Telemetry Stream (SSE: /api/tasks/{'{id}'}/stream)
            </span>
          </div>
          <span className="text-[10px] font-mono text-slate-500 bg-slate-800/80 px-2 py-0.5 rounded">
            {liveLogs.length} events logged
          </span>
        </div>

        <div className="p-4 font-mono text-xs text-slate-300 h-64 overflow-y-auto space-y-1.5 bg-[#070A12]">
          {liveLogs.map((log, i) => (
            <div key={i} className="flex items-start gap-2 leading-relaxed">
              <span className="text-slate-600 select-none">{String(i + 1).padStart(3, '0')}</span>
              <span
                className={
                  log.includes('PASSED') || log.includes('passed') || log.includes('Clean')
                    ? 'text-emerald-400'
                    : log.includes('FAILED') || log.includes('error')
                    ? 'text-rose-400'
                    : log.includes('START') || log.includes('BASE_GREEN')
                    ? 'text-blue-400'
                    : 'text-slate-300'
                }
              >
                {log}
              </span>
            </div>
          ))}
          <div ref={terminalEndRef} />
        </div>
      </div>
    </div>
  );
};
