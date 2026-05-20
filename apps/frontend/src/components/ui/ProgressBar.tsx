import { clsx } from "clsx";

export function ProgressBar({
  value,
  max = 10,
  variant = "default",
  className,
}: {
  value: number;
  max?: number;
  variant?: "default" | "danger" | "warning" | "success";
  className?: string;
}) {
  const pct = Math.min(100, (value / max) * 100);
  const colors = {
    default: "bg-indigo-500",
    danger: "bg-red-500",
    warning: "bg-amber-500",
    success: "bg-emerald-500",
  };
  return (
    <div className={clsx("h-1.5 rounded-full bg-slate-800 overflow-hidden", className)}>
      <div
        className={clsx("h-full rounded-full transition-all duration-500", colors[variant])}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}
