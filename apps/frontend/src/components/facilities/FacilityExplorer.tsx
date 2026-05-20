"use client";

import { useQuery } from "@tanstack/react-query";
import { facilitiesApi } from "@/api/facilities";
import { useAppStore } from "@/stores/appStore";
import { Badge } from "@/components/ui/badge";
import { useState } from "react";

export function FacilityExplorer() {
  const { globalRegionFilter, setRegionFilter } = useAppStore();
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["facilities", { region: globalRegionFilter, page }],
    queryFn: () => facilitiesApi.list({ region: globalRegionFilter ?? undefined, page, page_size: 15 }),
  });

  return (
    <div className="p-4 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold">Facility Registry</h2>
          <p className="text-[11px] text-muted-foreground">
            {data?.total ?? "—"} facilities indexed · IDP-parsed · schema-normalized
          </p>
        </div>
        {globalRegionFilter && (
          <button
            onClick={() => setRegionFilter(null)}
            className="text-[10px] text-violet-400 hover:text-violet-300 bg-violet-500/10 border border-violet-500/20 px-2.5 py-1 rounded-md"
          >
            {globalRegionFilter} ✕
          </button>
        )}
      </div>

      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <div className="grid grid-cols-[2fr_1fr_1fr_1fr_80px] gap-2 px-4 py-2.5 bg-secondary/50 border-b border-border">
          {["Facility", "Type", "Beds", "Doctors", "Status"].map((h) => (
            <span key={h} className="text-[9px] font-semibold text-muted-foreground uppercase tracking-wider">
              {h}
            </span>
          ))}
        </div>
        {isLoading ? (
          Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-12 border-b border-border bg-secondary/20 animate-pulse" />
          ))
        ) : (
          (data?.items ?? []).map((f) => (
            <div
              key={f.id}
              className="grid grid-cols-[2fr_1fr_1fr_1fr_80px] gap-2 px-4 py-2.5 border-b border-border last:border-none hover:bg-secondary/20 transition-colors cursor-pointer"
            >
              <div>
                <p className="text-[11px] font-medium truncate">{f.name}</p>
                <p className="text-[10px] text-muted-foreground">{f.address_city}, {f.address_region}</p>
              </div>
              <p className="text-[10px] text-muted-foreground self-center capitalize">{f.facility_type}</p>
              <p className="text-[10px] font-mono self-center">{f.capacity_beds ?? "—"}</p>
              <p className="text-[10px] font-mono self-center">{f.number_doctors ?? "—"}</p>
              <div className="self-center">
                <Badge variant="success">indexed</Badge>
              </div>
            </div>
          ))
        )}
      </div>

      {data && data.total > 15 && (
        <div className="flex items-center justify-between">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="text-[11px] px-3 py-1.5 rounded-md bg-secondary border border-border text-muted-foreground disabled:opacity-40 hover:text-foreground transition-colors"
          >
            Previous
          </button>
          <span className="text-[10px] text-muted-foreground">
            Page {page} of {Math.ceil(data.total / 15)}
          </span>
          <button
            onClick={() => setPage((p) => p + 1)}
            disabled={page * 15 >= data.total}
            className="text-[11px] px-3 py-1.5 rounded-md bg-secondary border border-border text-muted-foreground disabled:opacity-40 hover:text-foreground transition-colors"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
