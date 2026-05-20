/**
 * IDPPanel — full IDP agent interface.
 * Paste raw facility text → runs the agent pipeline → shows structured extraction,
 * validation flags, confidence scores, reasoning trace, and citations.
 */
"use client";

import { useState } from "react";
import { idpApi, IDPResponse } from "@/api/client";
import { AgentTrace } from "@/components/agents/AgentTrace";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { clsx } from "clsx";

const DEMO_TEXT = `Tamale Teaching Hospital is a 500-bed referral hospital in the Northern Region.
The hospital provides emergency medicine, general surgery, and limited pediatric care.
They claim to have an ICU with 12 beds. Equipment includes 2 ultrasound units and a basic X-ray machine.
They perform cesarean sections and appendectomies. The facility reports accepting trauma cases 24/7.
Staffing: 4 medical officers, 1 surgeon (visiting monthly), no anesthesiologist on record.
Power supply is unreliable — backup generator covers only the theater.
Oxygen available by cylinder only, no piped oxygen plant.`;

function ExtractionSection({ title, items, variant = "default" }: {
  title: string;
  items: string[];
  variant?: "default" | "warning";
}) {
  if (items.length === 0) return null;
  return (
    <div className="mb-4">
      <div className="text-[9px] font-semibold text-slate-500 uppercase tracking-widest mb-2">{title}</div>
      <div className="flex flex-wrap gap-1.5">
        {items.map((item, i) => (
          <span
            key={i}
            className={clsx(
              "rounded-md border px-2 py-0.5 text-[10px] font-mono",
              variant === "warning"
                ? "border-red-500/25 bg-red-500/10 text-red-300"
                : "border-slate-700 bg-slate-800 text-slate-300"
            )}
          >
            {item}
          </span>
        ))}
      </div>
    </div>
  );
}

export function IDPPanel() {
  const [text, setText] = useState(DEMO_TEXT);
  const [facilityName, setFacilityName] = useState("Tamale Teaching Hospital");
  const [region, setRegion] = useState("Northern");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<IDPResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function runPipeline() {
    if (!text.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await idpApi.parse({
        raw_text: text,
        facility_name: facilityName || undefined,
        region: region || undefined,
        save_result: false,
      });
      setResult(res);
    } catch (e: any) {
      setError(e.response?.data?.detail ?? "Pipeline failed. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }

  const desertVariant = result
    ? result.anomaly_risk_score > 0.75 ? "danger"
    : result.anomaly_risk_score > 0.4 ? "warning"
    : "success"
    : "default";

  return (
    <div className="grid grid-cols-2 gap-4 h-full">
      {/* ── Left: Input ─────────────────────────────────────────────── */}
      <div className="flex flex-col gap-3">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="block text-[10px] text-slate-500 mb-1 uppercase tracking-wide">Facility Name</label>
            <input
              value={facilityName}
              onChange={e => setFacilityName(e.target.value)}
              className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-[11px] text-slate-200 outline-none focus:border-indigo-500 transition-colors"
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="block text-[10px] text-slate-500 mb-1 uppercase tracking-wide">Region</label>
            <input
              value={region}
              onChange={e => setRegion(e.target.value)}
              className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-[11px] text-slate-200 outline-none focus:border-indigo-500 transition-colors"
              placeholder="Optional"
            />
          </div>
        </div>

        <div className="flex-1 flex flex-col">
          <label className="block text-[10px] text-slate-500 mb-1 uppercase tracking-wide">
            Facility Text — free-form, unstructured
          </label>
          <textarea
            value={text}
            onChange={e => setText(e.target.value)}
            rows={10}
            className="flex-1 w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2.5 text-[11px] font-mono text-slate-300 leading-relaxed outline-none focus:border-slate-600 resize-none transition-colors"
            placeholder="Paste facility description, medical notes, capability statements..."
          />
        </div>

        <button
          onClick={runPipeline}
          disabled={loading || !text.trim()}
          className="flex items-center justify-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 disabled:text-slate-600 px-4 py-2.5 text-sm font-semibold text-white transition-all"
        >
          {loading ? (
            <>
              <Spinner size={14} />
              Running Pipeline…
            </>
          ) : (
            "▶ Run IDP Agent Pipeline"
          )}
        </button>

        {/* Pipeline step indicators */}
        <div className="grid grid-cols-5 gap-1 text-center">
          {["Parse", "Validate", "Reason", "Desert", "Plan"].map((step, i) => (
            <div key={step} className={clsx(
              "rounded-md border py-1 text-[9px] font-mono",
              loading && i === 0 ? "border-indigo-500/40 bg-indigo-500/10 text-indigo-400" :
              result ? "border-emerald-500/20 bg-emerald-500/5 text-emerald-500" :
              "border-slate-800 text-slate-600"
            )}>
              {step}
            </div>
          ))}
        </div>

        {error && (
          <div className="rounded-lg border border-red-500/20 bg-red-500/5 px-3 py-2 text-[11px] text-red-400">
            {error}
          </div>
        )}
      </div>

      {/* ── Right: Results ──────────────────────────────────────────── */}
      <div className="overflow-y-auto pr-1">
        {!result && !loading && (
          <div className="flex h-40 items-center justify-center text-sm text-slate-600">
            Results will appear here after running the pipeline.
          </div>
        )}

        {result && (
          <div className="space-y-4 animate-[fadeIn_0.2s_ease-out]">
            {/* Scores */}
            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[10px] text-slate-500 uppercase tracking-wide mb-3">Confidence & Risk</div>
              <div className="space-y-2.5">
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[11px] text-slate-400">Extraction Confidence</span>
                    <span className="font-mono text-[11px] text-emerald-400">{result.confidence_score.toFixed(2)}</span>
                  </div>
                  <ProgressBar value={result.confidence_score} max={1} variant="success" />
                </div>
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[11px] text-slate-400">Anomaly Risk</span>
                    <span className={clsx(
                      "font-mono text-[11px]",
                      desertVariant === "danger" ? "text-red-400" :
                      desertVariant === "warning" ? "text-amber-400" : "text-emerald-400"
                    )}>
                      {result.anomaly_risk_score.toFixed(2)}
                    </span>
                  </div>
                  <ProgressBar value={result.anomaly_risk_score} max={1} variant={desertVariant as any} />
                </div>
              </div>
              <div className="flex items-center gap-2 mt-3 text-[10px] text-slate-500">
                <span className="font-mono">{result.processing_time_ms}ms</span>
                {result.mlflow_run_id && (
                  <span>· MLflow: <span className="font-mono text-slate-600">{result.mlflow_run_id.slice(0, 8)}</span></span>
                )}
              </div>
            </div>

            {/* Validation flags */}
            {result.validation_flags.length > 0 && (
              <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4">
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-[10px] font-semibold text-red-400 uppercase tracking-wide">
                    Validation Flags
                  </span>
                  <Badge variant="danger">{result.validation_flags.length}</Badge>
                </div>
                {result.validation_flags.map((flag, i) => (
                  <div key={i} className="text-[11px] text-red-300 mb-1 pl-2 border-l border-red-500/20">
                    {flag}
                  </div>
                ))}
              </div>
            )}

            {/* Extracted entities */}
            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[10px] text-slate-500 uppercase tracking-wide mb-3">Extracted Intelligence</div>
              <ExtractionSection title="Specialties" items={result.extracted_specialties} />
              <ExtractionSection title="Capabilities" items={result.extracted_capabilities} />
              <ExtractionSection title="Procedures" items={result.extracted_procedures} />
              <ExtractionSection title="Equipment" items={result.extracted_equipment} />
            </div>

            {/* Reasoning trace */}
            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <AgentTrace steps={result.reasoning_trace} mlflowRunId={result.mlflow_run_id} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
