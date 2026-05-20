/**
 * AgentTrace — renders the full LangGraph reasoning chain with step-level citations.
 * This is the explainability panel — critical for the hackathon judges.
 */
"use client";

import { ReasoningStep, CitationItem } from "@/api/client";
import { Badge } from "@/components/ui/Badge";
import { clsx } from "clsx";

const AGENT_COLORS: Record<string, { badge: string; border: string }> = {
  document_parser: { badge: "bg-indigo-500/15 text-indigo-400 border-indigo-500/20", border: "border-indigo-500/20" },
  validation_agent: { badge: "bg-amber-500/15 text-amber-400 border-amber-500/20", border: "border-amber-500/20" },
  capability_reasoner: { badge: "bg-teal-500/15 text-teal-400 border-teal-500/20", border: "border-teal-500/20" },
  desert_detector: { badge: "bg-red-500/15 text-red-400 border-red-500/20", border: "border-red-500/20" },
  ngo_planner: { badge: "bg-blue-500/15 text-blue-400 border-blue-500/20", border: "border-blue-500/20" },
};

const AGENT_LABELS: Record<string, string> = {
  document_parser: "PARSER",
  validation_agent: "VALIDATOR",
  capability_reasoner: "REASONER",
  desert_detector: "DESERT",
  ngo_planner: "PLANNER",
};

function CitationPill({ citation }: { citation: CitationItem }) {
  return (
    <div className="mt-2 rounded-md border border-slate-800 bg-slate-950 px-2.5 py-1.5">
      {citation.row_id && (
        <div className="font-mono text-[9px] text-teal-400 mb-1">{citation.row_id}</div>
      )}
      <div className="text-[10px] text-slate-400 leading-relaxed">
        {citation.source_text.length > 120
          ? citation.source_text.slice(0, 120) + "…"
          : citation.source_text}
      </div>
      <div className="flex items-center gap-1.5 mt-1">
        <div className="flex-1 h-[3px] rounded-full bg-slate-800 overflow-hidden">
          <div
            className="h-full bg-teal-500 rounded-full"
            style={{ width: `${Math.round(citation.relevance_score * 100)}%` }}
          />
        </div>
        <span className="font-mono text-[9px] text-slate-500">
          {citation.relevance_score.toFixed(2)}
        </span>
      </div>
    </div>
  );
}

function StepRow({ step, isLast }: { step: ReasoningStep; isLast: boolean }) {
  const agentKey = step.agent;
  const colors = AGENT_COLORS[agentKey] ?? { badge: "bg-slate-700 text-slate-300 border-slate-600", border: "border-slate-700" };
  const label = AGENT_LABELS[agentKey] ?? step.agent.toUpperCase();

  return (
    <div className={clsx("flex gap-3", !isLast && "pb-4")}>
      {/* Timeline line */}
      <div className="flex flex-col items-center">
        <div className={clsx(
          "w-2 h-2 rounded-full border mt-1 flex-shrink-0",
          colors.border, "bg-slate-900"
        )} />
        {!isLast && <div className="w-px flex-1 bg-slate-800 mt-1" />}
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1.5 flex-wrap">
          <span className={clsx(
            "inline-block rounded border px-1.5 py-0.5 text-[9px] font-mono font-semibold",
            colors.badge
          )}>
            {label}
          </span>
          <span className="text-[10px] text-slate-500 font-mono">{step.action}</span>
          {step.confidence !== null && (
            <span className="ml-auto text-[9px] font-mono text-slate-500">
              conf: {step.confidence.toFixed(2)}
            </span>
          )}
          {step.timestamp_ms !== null && (
            <span className="text-[9px] font-mono text-slate-600">
              {step.timestamp_ms}ms
            </span>
          )}
        </div>
        <div className="text-[11px] text-slate-300 leading-relaxed mb-1">
          {step.output_summary}
        </div>
        {step.citations.length > 0 && (
          <div className="space-y-1">
            {step.citations.slice(0, 2).map((c, i) => (
              <CitationPill key={i} citation={c} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export function AgentTrace({
  steps,
  mlflowRunId,
}: {
  steps: ReasoningStep[];
  mlflowRunId?: string | null;
}) {
  if (steps.length === 0) {
    return (
      <div className="text-center text-sm text-slate-500 py-8">
        No reasoning trace available. Run the IDP pipeline to generate one.
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <span className="text-xs font-semibold text-slate-400 uppercase tracking-wide">
          Agent Execution Trace
        </span>
        {mlflowRunId && (
          <span className="font-mono text-[9px] text-slate-600">
            run: {mlflowRunId.slice(0, 8)}
          </span>
        )}
      </div>
      <div>
        {steps.map((step, i) => (
          <StepRow key={step.step} step={step} isLast={i === steps.length - 1} />
        ))}
      </div>
    </div>
  );
}
