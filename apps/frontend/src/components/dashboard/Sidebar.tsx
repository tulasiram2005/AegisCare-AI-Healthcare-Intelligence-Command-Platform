"use client";

import { useAppStore } from "@/stores/appStore";
import { useQuery } from "@tanstack/react-query";
import { analyticsApi } from "@/api/facilities";
import { cn, formatDesertIndex } from "@/lib/utils";

export function Sidebar() {
  const { setView, activeView } = useAppStore();

  const { data: regions } = useQuery({
    queryKey: ["regions"],
    queryFn: analyticsApi.regions,
    staleTime: 60_000,
  });

  const sortedRegions = [...(regions ?? [])].sort(
    (a, b) => (b.desert_index ?? 0) - (a.desert_index ?? 0)
  );

  return (
    <aside className="w-48 bg-card border-r border-border flex flex-col overflow-y-auto shrink-0">
      {/* Desert signals */}
      <div className="p-3 border-b border-border">
        <p className="text-[9px] font-semibold tracking-widest text-muted-foreground uppercase mb-2 px-1">
          Desert Signals
        </p>
        <div className="space-y-0.5">
          {sortedRegions.slice(0, 8).map((r) => {
            const idx = r.desert_index ?? 0;
            const { color } = formatDesertIndex(idx);
            return (
              <button
                key={r.region}
                onClick={() => {
                  useAppStore.getState().setRegionFilter(r.region);
                  setView("facilities");
                }}
                className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md hover:bg-secondary/50 transition-colors group"
              >
                <span className="text-[10px] text-muted-foreground flex-1 text-left truncate group-hover:text-foreground">
                  {r.region}
                </span>
                <div className="w-14 h-1 bg-secondary rounded-full overflow-hidden">
                  <div
                    className={cn(
                      "h-full rounded-full transition-all",
                      idx >= 8 ? "bg-red-500" : idx >= 6 ? "bg-orange-500" : idx >= 4 ? "bg-amber-500" : "bg-green-500"
                    )}
                    style={{ width: `${idx * 10}%` }}
                  />
                </div>
                <span className={cn("text-[10px] font-mono w-6 text-right", color)}>
                  {idx.toFixed(1)}
                </span>
              </button>
            );
          })}
          {!regions && (
            <div className="space-y-1">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="h-6 bg-secondary/50 rounded-md animate-pulse" />
              ))}
            </div>
          )}
        </div>
      </div>
    </aside>
  );
}
