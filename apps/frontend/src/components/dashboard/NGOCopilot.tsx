/**
 * NGOCopilot — natural language planning interface.
 * Sends queries to the NGO Planner agent and renders ranked recommendations
 * with supporting evidence and citations.
 */
"use client";

import { useState } from "react";
import { idpApi, NGORecommendation, NGOQueryResponse } from "@/api/client";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { AgentTrace } from "@/components/agents/AgentTrace";
import { clsx } from "clsx";

const SUGGESTED_QUERIES = [
  "Where should mobile surgical units be deployed?",
  "Which regions lack pediatric emergency care?",
  "Which hospitals are over-reporting capabilities?",
  "Find facilities capable of trauma stabilization",
  "What are the top 3 NGO priorities for Northern Ghana?",
];

const PRIORITY_CONFIG = {
  critical: { label: "CRITICAL", class: "danger" as const },
  high: { label: "HIGH", class: "warning" as const },
  medium: { label: "MEDIUM", class: "info" as const },
  low: { label: "LOW", class: "default" as const },
};

function RecommendationCard({ rec }: { rec: NGORecommendation }) {
  const priority = PRIORITY_CONFIG[rec.priority] ?? PRIORITY_CONFIG.medium;
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 transition-colors hover:border-slate-700">
      <div className="flex items-start gap-3 mb-2">
        <div className="flex-shrink-0 w-6 h-6 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-[10px] font-mono text-slate-400">
          {rec.rank}
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <Badge variant={priority.class}>{priority.label}</Badge>
            <span className="text-[10px] text-slate-500 font-mono">{rec.target_region}</span>
            <span className="ml-auto text-[9px] font-mono text-slate-600">
              conf: {rec.confidence.toFixed(2)}
            </span>
          </div>
          <div className="text-[12px] font-semibold text-slate-200 mb-1">{rec.action}</div>
          <div className="text-[11px] text-slate-400 leading-relaxed mb-2">{rec.rationale}</div>
          {rec.expected_impact && (
            <div className="text-[10px] text-emerald-400">
              Expected impact: {rec.expected_impact}
            </div>
          )}
        </div>
      </div>
      {rec.supporting_evidence?.length > 0 && (
        <div className="mt-2 pl-9 space-y-1">
          {rec.supporting_evidence.slice(0, 1).map((e, i) => (
            <div key={i} className="rounded-md border border-slate-800 bg-slate-950 px-2.5 py-1.5">
              {e.row_id && <div className="font-mono text-[9px] text-teal-400 mb-0.5">{e.row_id}</div>}
              <div className="text-[10px] text-slate-500 leading-relaxed">
                {e.source_text.slice(0, 100)}…
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function NGOCopilot() {
  const [query, setQuery] = useState("");
  const [regionFilter, setRegionFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<NGOQueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showTrace, setShowTrace] = useState(false);

  async function runQuery() {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await idpApi.query({
        query,
        region_filter: regionFilter || undefined,
        include_citations: true,
        max_recommendations: 5,
      });
      setResult(res);
    } catch (e: any) {
      setError(e.response?.data?.detail ?? "Query failed. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 h-full">
      {/* Query input */}
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
        <div className="text-[10px] text-slate-500 uppercase tracking-wide mb-3">NGO Planning Assistant</div>
        <div className="flex gap-2 mb-3">
          <input
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={e => e.key === "Enter" && runQuery()}
            placeholder="Ask about healthcare gaps, deployment priorities, facility capabilities..."
            className="flex-1 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-[12px] text-slate-200 outline-none focus:border-indigo-500 transition-colors"
          />
          <input
            value={regionFilter}
            onChange={e => setRegionFilter(e.target.value)}
            placeholder="Region filter"
            className="w-36 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-[12px] text-slate-200 outline-none focus:border-slate-600 transition-colors"
          />
          <button
            onClick={runQuery}
            disabled={loading || !query.trim()}
            className="flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 disabled:text-slate-600 px-4 py-2 text-[12px] font-semibold text-white transition-all"
          >
            {loading ? <Spinner size={14} /> : "Ask"}
          </button>
        </div>

        {/* Suggested queries */}
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTED_QUERIES.map(q => (
            <button
              key={q}
              onClick={() => setQuery(q)}
              className="rounded-md border border-slate-800 bg-slate-950 px-2.5 py-1 text-[10px] text-slate-400 hover:text-slate-200 hover:border-slate-700 transition-colors"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/20 bg-red-500/5 px-3 py-2 text-[11px] text-red-400">
          {error}
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="flex-1 overflow-y-auto space-y-3">
          {/* Summary */}
          <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-semibold text-indigo-400 uppercase tracking-wide">
                Analysis Summary
              </span>
              <span className="font-mono text-[9px] text-slate-600">
                {result.processing_time_ms}ms
              </span>
            </div>
            <div className="text-[12px] text-slate-200 leading-relaxed">{result.summary}</div>
          </div>

          {/* Recommendations */}
          <div className="space-y-2">
            <div className="text-[10px] text-slate-500 uppercase tracking-wide">
              Ranked Recommendations
            </div>
            {result.recommendations.map(rec => (
              <RecommendationCard key={rec.rank} rec={rec} />
            ))}
          </div>

          {/* Reasoning trace toggle */}
          {result.reasoning_trace.length > 0 && (
            <div className="rounded-xl border border-slate-800 bg-slate-900">
              <button
                onClick={() => setShowTrace(v => !v)}
                className="w-full flex items-center justify-between px-4 py-3 text-[11px] text-slate-400 hover:text-slate-200 transition-colors"
              >
                <span>Agent reasoning trace</span>
                <span>{showTrace ? "▴" : "▾"}</span>
              </button>
              {showTrace && (
                <div className="px-4 pb-4">
                  <AgentTrace steps={result.reasoning_trace} />
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
