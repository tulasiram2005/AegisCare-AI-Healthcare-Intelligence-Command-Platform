"use client";

import { useAppStore } from "@/stores/appStore";
import { Badge } from "@/components/ui/badge";
import { confidenceColor, formatMs } from "@/lib/utils";

const AGENTS = [
  {
    name: "document_parser",
    label: "Document Parser",
    description: "Extracts specialties, procedures, equipment, staffing, and capabilities from free-form medical text using schema-driven LLM extraction.",
    color: "text-violet-400",
    bg: "bg-violet-500/10 border-violet-500/20",
  },
  {
    name: "validation_agent",
    label: "Validation Agent",
    description: "Cross-checks extracted claims against infrastructure dependency rules. Detects ICU-without-oxygen, impossible staffing, and over-reporting patterns.",
    color: "text-amber-400",
    bg: "bg-amber-500/10 border-amber-500/20",
  },
  {
    name: "capability_reasoner",
    label: "Capability Reasoner",
    description: "Infers true healthcare delivery capability by applying structured downgrade rules. Flags claims unsupported by confirmed infrastructure.",
    color: "text-teal-400",
    bg: "bg-teal-500/10 border-teal-500/20",
  },
  {
    name: "desert_detector",
    label: "Desert Detector",
    description: "Computes medical desert index across 4 dimensions: emergency readiness, specialty coverage, infrastructure quality, geographic accessibility.",
    color: "text-red-400",
    bg: "bg-red-500/10 border-red-500/20",
  },
  {
    name: "ngo_planner",
    label: "NGO Planner",
    description: "Generates ranked, evidence-backed operational recommendations for NGO deployment decisions. RAG-grounded. Supports natural language queries.",
    color: "text-blue-400",
    bg: "bg-blue-500/10 border-blue-500/20",
  },
];

export function AgentTraceView() {
  const { lastIDPResult } = useAppStore();
  const trace = lastIDPResult?.reasoning_trace ?? [];

  return (
    <div className="p-4 space-y-4">
      <div>
        <h2 className="text-base font-semibold tracking-tight">Agent Orchestration</h2>
        <p className="text-[11px] text-muted-foreground">
          LangGraph multi-agent pipeline · stateful execution · optional MLflow tracing
        </p>
      </div>

      {/* Agent cards */}
      <div className="grid grid-cols-3 gap-3">
        {AGENTS.map((agent) => {
          const step = trace.find((s) => s.agent === agent.name);
          return (
            <div
              key={agent.name}
              className={`bg-card border rounded-lg p-3 transition-all ${
                step ? "border-border" : "border-border/50 opacity-70"
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className={`text-[10px] font-semibold ${agent.color}`}>{agent.label}</span>
                <span
                  className={`text-[9px] font-mono px-2 py-0.5 rounded border ${
                    step ? agent.bg + " " + agent.color : "bg-secondary text-muted-foreground border-border"
                  }`}
                >
                  {step ? "done" : "idle"}
                </span>
              </div>
              <p className="text-[10px] text-muted-foreground leading-relaxed mb-2">
                {agent.description}
              </p>
              {step && (
                <div className="space-y-1 pt-2 border-t border-border">
                  <p className="text-[9px] text-muted-foreground">
                    Confidence:{" "}
                    <span className={`font-mono ${confidenceColor(step.confidence ?? 0)}`}>
                      {(step.confidence ?? 0).toFixed(2)}
                    </span>
                  </p>
                  <p className="text-[9px] text-muted-foreground">
                    Time:{" "}
                    <span className="font-mono text-foreground">
                      {step.timestamp_ms ? formatMs(step.timestamp_ms) : "—"}
                    </span>
                  </p>
                  <p className="text-[9px] text-muted-foreground line-clamp-2">
                    {step.output_summary}
                  </p>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Trace log */}
      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <div className="px-4 py-2.5 bg-secondary/50 border-b border-border flex items-center justify-between">
          <span className="text-[11px] font-semibold">Execution Trace</span>
          {lastIDPResult?.mlflow_run_id && (
            <span className="text-[9px] font-mono text-muted-foreground">
              MLflow: {lastIDPResult.mlflow_run_id.slice(0, 16)}
            </span>
          )}
        </div>
        {trace.length > 0 ? (
          trace.map((step, i) => (
            <div
              key={i}
              className="flex gap-3 px-4 py-2.5 border-b border-border last:border-none hover:bg-secondary/20"
            >
              <span className="text-[9px] font-mono text-muted-foreground w-12 shrink-0 pt-0.5">
                step:{step.step}
              </span>
              <span
                className={`text-[9px] font-mono px-2 py-0.5 h-fit rounded border shrink-0 ${
                  AGENTS.find((a) => a.name === step.agent)?.bg ?? "bg-secondary border-border"
                } ${AGENTS.find((a) => a.name === step.agent)?.color ?? "text-muted-foreground"}`}
              >
                {step.agent.replace(/_/g, " ").toUpperCase()}
              </span>
              <span className="text-[10px] text-foreground/80 flex-1 leading-relaxed">
                {step.output_summary}
                {step.citations.slice(0, 2).map((c, ci) => (
                  <span
                    key={ci}
                    className="ml-1 text-[9px] font-mono bg-secondary text-teal-400 px-1 py-0.5 rounded"
                  >
                    {c.row_id ?? `cite:${ci}`}
                  </span>
                ))}
              </span>
            </div>
          ))
        ) : (
          <div className="p-6 text-center text-[11px] text-muted-foreground">
            No trace available — run the IDP Agent to see execution trace.
          </div>
        )}
      </div>
    </div>
  );
}
