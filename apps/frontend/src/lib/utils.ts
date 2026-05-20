import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDesertIndex(index: number): { label: string; color: string } {
  if (index >= 8) return { label: "Critical", color: "text-red-400" };
  if (index >= 6) return { label: "High", color: "text-orange-400" };
  if (index >= 4) return { label: "Moderate", color: "text-amber-400" };
  return { label: "Low", color: "text-green-400" };
}

export function severityColor(severity: string): string {
  switch (severity) {
    case "critical": return "text-red-400";
    case "high": return "text-orange-400";
    case "medium": return "text-amber-400";
    case "low": return "text-green-400";
    default: return "text-muted-foreground";
  }
}

export function confidenceColor(score: number): string {
  if (score >= 0.8) return "text-green-400";
  if (score >= 0.6) return "text-amber-400";
  return "text-red-400";
}

export function formatMs(ms: number): string {
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(1)}s`;
}
