/**
 * MetricCard — used in dashboard header row.
 * Shows a labelled metric value with optional delta indicator.
 */
import { ReactNode } from "react";
import { clsx } from "clsx";

interface MetricCardProps {
  label: string;
  value: string | number;
  delta?: string;
  deltaVariant?: "up" | "down" | "neutral";
  icon?: ReactNode;
  className?: string;
}

const deltaColors: Record<string, string> = {
  up: "text-red-400",
  down: "text-emerald-400",
  neutral: "text-slate-400",
};

export function MetricCard({ label, value, delta, deltaVariant = "neutral", icon, className }: MetricCardProps) {
  return (
    <div className={clsx(
      "rounded-xl border border-slate-800 bg-slate-900 p-4 transition-colors hover:border-slate-700",
      className
    )}>
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-slate-400 uppercase tracking-wide">{label}</span>
        {icon && <span className="text-slate-500">{icon}</span>}
      </div>
      <div className="text-2xl font-bold font-mono text-slate-100 tracking-tight">{value}</div>
      {delta && (
        <div className={clsx("text-xs mt-1.5 font-medium", deltaColors[deltaVariant])}>
          {delta}
        </div>
      )}
    </div>
  );
}
