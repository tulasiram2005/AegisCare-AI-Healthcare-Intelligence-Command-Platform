"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { idpApi } from "@/api/idp";
import { useAppStore } from "@/stores/appStore";
import { Badge } from "@/components/ui/badge";
import { confidenceColor, formatMs, severityColor } from "@/lib/utils";
import type { IDPResponse, ReasoningStep } from "@/types/api";
import { Loader2, Play, ChevronDown, ChevronRight } from "lucide-react";
import toast from "react-hot-toast";

const SAMPLE_TEXT = `Tamale Teaching Hospital is a 500-bed referral hospital in the Northern Region of Ghana. The hospital provides emergency medicine, general surgery, and limited pediatric care. They claim to have an ICU with 12 beds. Equipment includes 2 ultrasound units and a basic X-ray machine. They perform cesarean sections and appendectomies. The facility reports accepting trauma cases 24/7. Staffing: 4 medical officers, 1 surgeon (visiting monthly), no anesthesiologist on record. Power supply is unreliable — backup generator covers only the theater. No piped oxygen infrastructure confirmed.`;

function ReasoningStepCard({ step, expanded, onToggle }: {
  step: ReasoningStep;
  expanded: boolean;
  onToggle: () => void;
}) {
  const agentColors: Record<string, string> = {
    document_parser: "text-violet-400 bg-violet-500/10 border-violet-500/20",
    validation_agent: "text-amber-400 bg-amber-500/10 border-amber-500/20",
    capability_reasoner: "text-teal-400 bg-teal-500/10 border-teal-500/20",
    desert_detector: "text-red-400 bg-red-500/10 border-red-500/20",
    ngo_planner: "text-blue-400 bg-blue-500/10 border-blue-500/20",
  };
  const color = agentColors[step.agent] ?? "text-muted-foreground bg-secondary";

  return (
    <div className="bg-secondary/30 border border-border rounded-lg overflow-hidden">
      <button
        onClick={onToggle}
        className="w-full flex items-center gap-3 p-3 hover:bg-secondary/50 transition-colors text-left"
      >
        <span className="text-[9px] font-mono text-muted-foreground w-6">{step.step}</span>
        <span className={`text-[9px] font-mono px-2 py-0.5 rounded border ${color}`}>
          {step.agent.replace("_", " ").toUpperCase()}
        </span>
        <span className="text-[10px] text-muted-foreground flex-1 truncate">{step.action}</span>
        {step.confidence != null && (
          <span className={`text-[10px] font-mono ${confidenceColor(step.confidence)}`}>
            {step.confidence.toFixed(2)}
          </span>
        )}
        {step.timestamp_ms != null && (
          <span className="text-[9px] text-muted-foreground font-mono">
            {formatMs(step.timestamp_ms)}
          </span>
        )}
        {expanded ? (
          <ChevronDown className="w-3 h-3 text-muted-foreground" />
        ) : (
          <ChevronRight className="w-3 h-3 text-muted-foreground" />
        )}
      </button>
      {expanded && (
        <div className="px-4 pb-3 space-y-2 border-t border-border">
          <div className="mt-2">
            <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-1">Input</p>
            <p className="text-[10px] text-foreground/80">{step.input_summary}</p>
          </div>
          <div>
            <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-1">Output</p>
            <p className="text-[10px] text-foreground/80">{step.output_summary}</p>
          </div>
          {step.citations.length > 0 && (
            <div>
              <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-1">
                Citations ({step.citations.length})
              </p>
              {step.citations.map((c, i) => (
                <div key={i} className="flex items-start gap-2 py-1 border-t border-border/50">
                  <span className="text-[9px] font-mono text-teal-400 shrink-0">
                    {c.row_id ?? `src:${i}`}
                  </span>
                  <span className="text-[9px] text-muted-foreground flex-1 line-clamp-2">
                    {c.source_text}
                  </span>
                  <span className="text-[9px] font-mono text-muted-foreground shrink-0">
                    {c.relevance_score.toFixed(3)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ResultPanel({ result }: { result: IDPResponse }) {
  const [expandedSteps, setExpandedSteps] = useState<Set<number>>(new Set([0]));

  const toggleStep = (i: number) => {
    setExpandedSteps((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  };

  return (
    <div className="space-y-4">
      {/* Confidence / risk */}
      <div className="grid grid-cols-3 gap-2">
        <div className="bg-card border border-border rounded-lg p-3">
          <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-1">Confidence</p>
          <p className={`text-xl font-bold font-mono ${confidenceColor(result.confidence_score)}`}>
            {result.confidence_score.toFixed(2)}
          </p>
        </div>
        <div className="bg-card border border-border rounded-lg p-3">
          <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-1">Anomaly Risk</p>
          <p className={`text-xl font-bold font-mono ${result.anomaly_risk_score > 0.6 ? "text-red-400" : "text-amber-400"}`}>
            {result.anomaly_risk_score.toFixed(2)}
          </p>
        </div>
        <div className="bg-card border border-border rounded-lg p-3">
          <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-1">Processing</p>
          <p className="text-xl font-bold font-mono text-foreground">
            {formatMs(result.processing_time_ms)}
          </p>
        </div>
      </div>

      {/* Extracted entities */}
      <div className="grid grid-cols-2 gap-3">
        {[
          { label: "Specialties", items: result.extracted_specialties, accent: "violet" },
          { label: "Procedures", items: result.extracted_procedures, accent: "teal" },
          { label: "Equipment", items: result.extracted_equipment, accent: "blue" },
          { label: "Capabilities", items: result.extracted_capabilities, accent: "green" },
        ].map(({ label, items, accent }) => (
          <div key={label} className="bg-card border border-border rounded-lg p-3">
            <p className="text-[9px] text-muted-foreground uppercase tracking-wide mb-2">{label}</p>
            <div className="flex flex-wrap gap-1">
              {items.length > 0 ? (
                items.map((item, i) => (
                  <span
                    key={i}
                    className="text-[9px] bg-secondary border border-border px-2 py-0.5 rounded text-foreground/80"
                  >
                    {item}
                  </span>
                ))
              ) : (
                <span className="text-[10px] text-muted-foreground">None extracted</span>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Validation flags */}
      {result.validation_flags.length > 0 && (
        <div className="bg-red-500/5 border border-red-500/20 rounded-lg p-3">
          <p className="text-[9px] text-red-400 uppercase tracking-wide mb-2 font-semibold">
            Validation Flags ({result.validation_flags.length})
          </p>
          {result.validation_flags.map((flag, i) => (
            <p key={i} className="text-[10px] text-foreground/80 py-0.5 flex gap-2">
              <span className="text-red-400">⚠</span> {flag}
            </p>
          ))}
        </div>
      )}

      {/* Reasoning trace */}
      <div>
        <p className="text-[11px] font-semibold mb-2">Agent Reasoning Trace</p>
        <div className="space-y-1.5">
          {result.reasoning_trace.map((step, i) => (
            <ReasoningStepCard
              key={i}
              step={step}
              expanded={expandedSteps.has(i)}
              onToggle={() => toggleStep(i)}
            />
          ))}
        </div>
      </div>

      {/* MLflow run ID */}
      {result.mlflow_run_id && (
        <p className="text-[9px] text-muted-foreground font-mono">
          MLflow run: {result.mlflow_run_id}
        </p>
      )}
    </div>
  );
}

export function IDPView() {
  const { setIDPResult } = useAppStore();
  const [text, setText] = useState(SAMPLE_TEXT);
  const [facilityName, setFacilityName] = useState("Tamale Teaching Hospital");
  const [region, setRegion] = useState("Northern");
  const [result, setResult] = useState<IDPResponse | null>(null);

  const mutation = useMutation({
    mutationFn: idpApi.parse,
    onSuccess: (data) => {
      setResult(data);
      setIDPResult(data);
      toast.success("IDP pipeline complete");
    },
    onError: (err: Error) => {
      toast.error(`Pipeline failed: ${err.message}`);
    },
  });

  const run = () => {
    if (!text.trim()) return;
    mutation.mutate({
      raw_text: text,
      facility_name: facilityName,
      region,
      save_result: false,
    });
  };

  return (
    <div className="p-4 grid grid-cols-2 gap-4 h-full">
      {/* Input panel */}
      <div className="space-y-3 flex flex-col">
        <div>
          <h2 className="text-base font-semibold tracking-tight">Intelligent Document Parser</h2>
          <p className="text-[11px] text-muted-foreground">
            5-agent LangGraph pipeline · schema extraction · validation · desert scoring
          </p>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="text-[9px] text-muted-foreground uppercase tracking-wide block mb-1">
              Facility Name
            </label>
            <input
              value={facilityName}
              onChange={(e) => setFacilityName(e.target.value)}
              className="w-full bg-secondary border border-border rounded-md px-2.5 py-1.5 text-[11px] text-foreground outline-none focus:border-violet-500/50 transition-colors"
            />
          </div>
          <div>
            <label className="text-[9px] text-muted-foreground uppercase tracking-wide block mb-1">
              Region
            </label>
            <input
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              className="w-full bg-secondary border border-border rounded-md px-2.5 py-1.5 text-[11px] text-foreground outline-none focus:border-violet-500/50 transition-colors"
            />
          </div>
        </div>

        <div className="flex-1 flex flex-col">
          <label className="text-[9px] text-muted-foreground uppercase tracking-wide block mb-1">
            Facility Text (free-form)
          </label>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="flex-1 min-h-48 bg-secondary border border-border rounded-md px-3 py-2 text-[11px] font-mono text-foreground/80 outline-none focus:border-violet-500/50 transition-colors resize-none leading-relaxed"
            placeholder="Paste free-form facility description, medical notes, or capability statements..."
          />
        </div>

        {/* Pipeline steps */}
        <div className="flex gap-0 rounded-lg overflow-hidden border border-border">
          {[
            { label: "Parse", color: "text-violet-400" },
            { label: "Validate", color: "text-amber-400" },
            { label: "Reason", color: "text-teal-400" },
            { label: "Detect", color: "text-red-400" },
            { label: "Plan", color: "text-blue-400" },
          ].map(({ label, color }, i) => (
            <div
              key={label}
              className="flex-1 py-2 px-2 bg-secondary/30 border-r border-border last:border-none text-center"
            >
              <span className={`text-[9px] font-mono ${color}`}>{i + 1}</span>
              <p className="text-[9px] text-foreground/70 mt-0.5">{label}</p>
            </div>
          ))}
        </div>

        <button
          onClick={run}
          disabled={mutation.isPending || !text.trim()}
          className="flex items-center justify-center gap-2 bg-violet-600 hover:bg-violet-500 disabled:bg-secondary disabled:text-muted-foreground text-white text-[11px] font-semibold py-2.5 rounded-lg transition-colors"
        >
          {mutation.isPending ? (
            <>
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              Running Pipeline...
            </>
          ) : (
            <>
              <Play className="w-3.5 h-3.5" />
              Run IDP Pipeline
            </>
          )}
        </button>
      </div>

      {/* Result panel */}
      <div className="overflow-y-auto">
        {result ? (
          <ResultPanel result={result} />
        ) : (
          <div className="h-full flex items-center justify-center">
            <div className="text-center space-y-2">
              <div className="w-12 h-12 rounded-full bg-secondary flex items-center justify-center mx-auto">
                <Play className="w-5 h-5 text-muted-foreground" />
              </div>
              <p className="text-[11px] text-muted-foreground">
                Run the IDP pipeline to see structured extraction results,
                <br />
                validation flags, reasoning trace, and citations.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
