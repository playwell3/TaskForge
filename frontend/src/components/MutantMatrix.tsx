import React from 'react';
import { useTaskForgeStore } from '../stores/useTaskForgeStore';
import { ShieldCheck, ShieldAlert, Cpu, CheckCircle2, XCircle } from 'lucide-react';

export const MutantMatrix: React.FC = () => {
  const { verifierState } = useTaskForgeStore();

  const mutants = verifierState?.mutant_audit?.mutations || verifierState?.mutants || [];

  if (mutants.length === 0) {
    return (
      <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-6 text-center text-slate-500">
        <Cpu className="w-8 h-8 mx-auto mb-2 opacity-40 text-slate-400" />
        <p className="text-sm font-medium">No AST mutants available for this task.</p>
        <p className="text-xs text-slate-600 mt-1">Run verification or load demo data to view mutation matrix.</p>
      </div>
    );
  }

  const killedCount = mutants.filter((m) => m.killed).length;
  const totalCount = mutants.length;
  const killRate = totalCount > 0 ? (killedCount / totalCount) * 100 : 0;
  const passedThreshold = killRate >= 80;

  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden shadow-xl">
      {/* Header */}
      <div className="p-4 bg-slate-950/60 border-b border-slate-800 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-purple-500/10 text-purple-400 border border-purple-500/20">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              AST Mutation Kill-Rate Matrix
              <span className="text-xs font-mono px-2 py-0.5 rounded bg-purple-950/60 border border-purple-800/40 text-purple-300">
                Gate 4: MUTANT_RED
              </span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Deterministic semantic mutants injected into reference patch to eliminate vacuous tests
            </p>
          </div>
        </div>

        {/* Kill score badge */}
        <div className="flex items-center space-x-4">
          <div className="text-right">
            <div className="text-xs text-slate-400 font-medium">Mutant Kill Score</div>
            <div className="text-base font-bold font-mono text-slate-100">
              {killedCount}/{totalCount}{' '}
              <span className={passedThreshold ? 'text-emerald-400' : 'text-rose-400'}>
                ({killRate.toFixed(1)}%)
              </span>
            </div>
          </div>
          <div
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border text-xs font-semibold ${
              passedThreshold
                ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/50'
                : 'bg-rose-950/40 text-rose-300 border-rose-800/50'
            }`}
          >
            {passedThreshold ? (
              <>
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
                <span>Rigor Verified (&ge;80%)</span>
              </>
            ) : (
              <>
                <ShieldAlert className="w-4 h-4 text-rose-400" />
                <span>Under Threshold (&lt;80%)</span>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/80 text-slate-400 uppercase tracking-wider font-mono border-b border-slate-800/80">
            <tr>
              <th className="py-2.5 px-4 font-semibold">Mutant ID</th>
              <th className="py-2.5 px-4 font-semibold">Mutation Type</th>
              <th className="py-2.5 px-4 font-semibold">Location</th>
              <th className="py-2.5 px-4 font-semibold">Semantic Mutation Diff</th>
              <th className="py-2.5 px-4 font-semibold text-right">Result</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60 font-mono">
            {mutants.map((mutant) => (
              <tr
                key={mutant.mutant_id}
                className="hover:bg-slate-800/30 transition-colors group"
              >
                <td className="py-3 px-4 font-bold text-slate-300 whitespace-nowrap">
                  {mutant.mutant_id}
                </td>
                <td className="py-3 px-4 whitespace-nowrap">
                  <span className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700/60 text-slate-300 font-sans text-[11px] font-medium">
                    {mutant.mutant_type.replace(/_/g, ' ')}
                  </span>
                </td>
                <td className="py-3 px-4 text-slate-400 text-xs font-mono whitespace-nowrap">
                  {mutant.file_path}:{mutant.line_number}
                </td>
                <td className="py-3 px-4 font-mono text-[11px] max-w-md">
                  <div className="space-y-1">
                    <div className="text-rose-400 bg-rose-950/30 border border-rose-900/30 px-2 py-0.5 rounded truncate">
                      - {mutant.original_code_snippet}
                    </div>
                    <div className="text-emerald-400 bg-emerald-950/30 border border-emerald-900/30 px-2 py-0.5 rounded truncate">
                      + {mutant.mutated_code_snippet}
                    </div>
                  </div>
                </td>
                <td className="py-3 px-4 text-right whitespace-nowrap">
                  {mutant.killed ? (
                    <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded bg-emerald-950/60 border border-emerald-800/50 text-emerald-300 text-xs font-semibold font-sans">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      <span>Killed</span>
                    </span>
                  ) : (
                    <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded bg-rose-950/60 border border-rose-800/50 text-rose-300 text-xs font-semibold font-sans">
                      <XCircle className="w-3.5 h-3.5 text-rose-400" />
                      <span>Survived</span>
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Footer */}
      <div className="p-3 bg-slate-950/40 border-t border-slate-800/80 text-[11px] text-slate-400 flex items-center justify-between">
        <span>A killed mutant proves that the test suite detects semantic regressions in business logic.</span>
        <span className="font-mono text-slate-500">Tree-sitter AST Mutation Engine v1.4</span>
      </div>
    </div>
  );
};
