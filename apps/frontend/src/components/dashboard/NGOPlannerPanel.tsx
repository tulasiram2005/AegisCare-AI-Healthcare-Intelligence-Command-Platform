"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { idpApi } from "@/api/idp";
import { useAppStore } from "@/stores/appStore";
import { Loader2, Send } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { confidenceColor } from "@/lib/utils";
import toast from "react-hot-toast";

const QUICK_QUERIES = [
  "Where should mobile surgical units be deployed?",
  "Which regions lack pediatric emergency care?",
  "Which facilities are over-reporting capabilities?",
  "Find hospitals capable of trauma stabilization.",
];

export function NGOPlannerPanel() {
  const { setNGOResponse, lastNGOResponse } = useAppStore();
  const [query, setQuery] = useState("");

  const mutation = useMutation({
    mutationFn: idpApi.query,
    onSuccess: (data) => {
      setNGOResponse(data);
    },
    onError: (err: Error) => toast.error(`Query failed: ${err.message}`),
  });

  const run = (q: string) => {
    if (!q.trim()) return;
    mutation.mutate({ query: q, include_citations: true, max_recommendations: 5 });
  };

  const resp = lastNGOResponse;

  return (
    <aside className="w-72 bg-card border-l border-border flex flex-col overflow-hidden shrink-0">
      <div className="p-3 border-b border-border">
        <div className="flex items-center justify-between mb-2">
          <span className="text-[11px] font-semibold">NGO Planner</span>
          <span className="text-[9px] bg-violet-500/10 text-violet-400 border border-violet-500/20 rounded px-1.5 py-0.5 font-mono">
            AI
          </span>
        </div>
        <p className="text-[10px] text-muted-foreground leading-relaxed">
          Ask operational planning questions about healthcare gaps, deployment priorities, or facility capabilities.
        </p>
      </div>

      {/* Response */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {resp ? (
          <>
            <div className="text-[10px] text-foreground/90 leading-relaxed bg-secondary/50 border border-border rounded-lg p-2.5">
              {resp.summary}
            </div>
            {resp.recommendations.map((rec) => (
              <div key={rec.rank} className="bg-secondary/30 border border-border rounded-lg p-2.5 space-y-1.5">
                <div className="flex items-center gap-1.5">
                  <span className="text-[9px] font-mono text-muted-foreground">#{rec.rank}</span>
                  <Badge
                    variant={
                      rec.priority === "critical"
                        ? "danger"
                        : rec.priority === "high"
                        ? "warning"
                        : "muted"
                    }
                  >
                    {rec.priority}
                  </Badge>
                  <span className="text-[9px] text-muted-foreground ml-auto font-mono">
                    {rec.target_region}
                  </span>
                </div>
                <p className="text-[10px] font-medium text-foreground">{rec.action}</p>
                <p className="text-[9px] text-muted-foreground leading-relaxed">{rec.rationale}</p>
                <p className="text-[9px] text-teal-400">{rec.expected_impact}</p>
                <p className={`text-[9px] font-mono ${confidenceColor(rec.confidence)}`}>
                  confidence: {rec.confidence.toFixed(2)}
                </p>
              </div>
            ))}
          </>
        ) : (
          <div className="text-[10px] text-muted-foreground text-center py-4">
            Ask a question to get AI-powered recommendations
          </div>
        )}
      </div>

      {/* Quick chips */}
      <div className="p-3 border-t border-border space-y-2">
        <div className="flex flex-wrap gap-1">
          {QUICK_QUERIES.map((q) => (
            <button
              key={q}
              onClick={() => { setQuery(q); run(q); }}
              className="text-[9px] bg-secondary border border-border rounded-md px-2 py-1 text-muted-foreground hover:text-foreground hover:border-border/80 transition-colors text-left"
            >
              {q.slice(0, 30)}...
            </button>
          ))}
        </div>
        <div className="flex gap-1.5">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run(query)}
            placeholder="Ask the NGO Planner..."
            className="flex-1 bg-secondary border border-border rounded-md px-2.5 py-1.5 text-[11px] text-foreground outline-none focus:border-violet-500/50 transition-colors"
          />
          <button
            onClick={() => run(query)}
            disabled={mutation.isPending || !query.trim()}
            className="p-1.5 bg-violet-600 hover:bg-violet-500 disabled:bg-secondary rounded-md transition-colors"
          >
            {mutation.isPending ? (
              <Loader2 className="w-3.5 h-3.5 text-white animate-spin" />
            ) : (
              <Send className="w-3.5 h-3.5 text-white" />
            )}
          </button>
        </div>
      </div>
    </aside>
  );
}
