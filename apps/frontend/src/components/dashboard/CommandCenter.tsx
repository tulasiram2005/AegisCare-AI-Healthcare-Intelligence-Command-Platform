"use client";

import { useQuery } from "@tanstack/react-query";
import { analyticsApi, facilitiesApi } from "@/api/facilities";
import { Badge } from "@/components/ui/badge";
import { formatDesertIndex, confidenceColor, severityColor } from "@/lib/utils";
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid, Cell,
} from "recharts";
import { AlertTriangle, Activity, Users, Building2 } from "lucide-react";
import { useAppStore } from "@/stores/appStore";

const CHART_COLORS = {
  violet: "#6c63ff",
  teal: "#00c9a7",
  red: "#ef4444",
  amber: "#fbbf24",
  green: "#22c55e",
};

export function CommandCenter() {
  const { setView, selectFacility } = useAppStore();

  const { data: regions } = useQuery({
    queryKey: ["regions"],
    queryFn: analyticsApi.regions,
  });

  const { data: anomalies } = useQuery({
    queryKey: ["anomalies", { reviewed: false }],
    queryFn: () => analyticsApi.anomalyFeed({ reviewed: false }),
  });

  const { data: facilityList } = useQuery({
    queryKey: ["facilities", { page: 1 }],
    queryFn: () => facilitiesApi.list({ page: 1, page_size: 8 }),
  });

  const { data: deserts } = useQuery({
    queryKey: ["deserts", { min_index: 5 }],
    queryFn: () => analyticsApi.deserts({ min_index: 5 }),
  });

  // Summary metrics
  const totalFacilities = facilityList?.total ?? 0;
  const criticalDeserts = (deserts ?? []).filter((d) => d.overall_desert_index >= 8).length;
  const unreviewed = (anomalies ?? []).length;

  const chartData = (regions ?? []).map((r) => ({
    name: r.region?.replace(" Region", "").replace("Greater ", "G.") ?? "?",
    desertIndex: r.desert_index ?? 0,
    facilities: r.facility_count,
    beds: (r.total_beds ?? 0) / 100,
  }));

  return (
    <div className="p-4 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base font-semibold tracking-tight">Healthcare Command Center</h1>
          <p className="text-[11px] text-muted-foreground">
            Ghana National Health Intelligence · Virtue Foundation
          </p>
        </div>
        <div className="flex items-center gap-1.5 bg-teal-500/10 border border-teal-500/20 rounded-full px-3 py-1 text-[10px] text-teal-400">
          <span className="w-1.5 h-1.5 rounded-full bg-teal-400 animate-pulse" />
          Real-time
        </div>
      </div>

      {/* Alert banner */}
      {unreviewed > 0 && (
        <div className="bg-red-500/8 border border-red-500/20 rounded-lg p-3 flex gap-3">
          <AlertTriangle className="w-4 h-4 text-red-400 mt-0.5 shrink-0" />
          <div className="text-[11px] text-foreground/90 leading-relaxed">
            <span className="font-mono text-[9px] bg-red-500/15 text-red-400 px-1.5 py-0.5 rounded mr-1">
              ANOMALY
            </span>
            {unreviewed} facilities flagging capability inconsistencies — ICU claims without
            confirmed oxygen infrastructure or qualified staffing. Validation required.
          </div>
        </div>
      )}

      {/* Metric cards */}
      <div className="grid grid-cols-4 gap-3">
        {[
          {
            label: "Facilities Indexed",
            value: totalFacilities || "—",
            color: "text-violet-400",
            icon: Building2,
          },
          {
            label: "Medical Deserts",
            value: criticalDeserts || (deserts?.length ?? "—"),
            color: "text-red-400",
            icon: AlertTriangle,
          },
          {
            label: "Anomalies Pending",
            value: unreviewed || "—",
            color: "text-amber-400",
            icon: Activity,
          },
          {
            label: "Regions Covered",
            value: regions?.length ?? "—",
            color: "text-teal-400",
            icon: Users,
          },
        ].map((card) => (
          <div
            key={card.label}
            className="bg-card border border-border rounded-lg p-3"
          >
            <p className="text-[10px] text-muted-foreground mb-1.5 font-medium">
              {card.label}
            </p>
            <p className={`text-2xl font-bold font-mono tracking-tight ${card.color}`}>
              {card.value}
            </p>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-card border border-border rounded-lg p-3">
          <p className="text-[11px] font-semibold mb-3">Desert Index by Region</p>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={130}>
              <BarChart data={chartData} margin={{ left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 40% 14%)" />
                <XAxis dataKey="name" tick={{ fontSize: 9, fill: "#9898b8" }} />
                <YAxis domain={[0, 10]} tick={{ fontSize: 9, fill: "#9898b8" }} />
                <Tooltip
                  contentStyle={{
                    background: "hsl(222 47% 7%)",
                    border: "1px solid hsl(222 40% 14%)",
                    borderRadius: "6px",
                    fontSize: "11px",
                  }}
                />
                <Bar dataKey="desertIndex" radius={[3, 3, 0, 0]}>
                  {chartData.map((entry, i) => (
                    <Cell
                      key={i}
                      fill={
                        entry.desertIndex >= 8
                          ? CHART_COLORS.red
                          : entry.desertIndex >= 5
                          ? CHART_COLORS.amber
                          : CHART_COLORS.green
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-32 flex items-center justify-center">
              <div className="text-[10px] text-muted-foreground">
                No region data — run ingestion
              </div>
            </div>
          )}
        </div>

        <div className="bg-card border border-border rounded-lg p-3">
          <p className="text-[11px] font-semibold mb-3">Facility Bed Capacity</p>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={130}>
              <AreaChart data={chartData} margin={{ left: -20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 40% 14%)" />
                <XAxis dataKey="name" tick={{ fontSize: 9, fill: "#9898b8" }} />
                <YAxis tick={{ fontSize: 9, fill: "#9898b8" }} />
                <Tooltip
                  contentStyle={{
                    background: "hsl(222 47% 7%)",
                    border: "1px solid hsl(222 40% 14%)",
                    borderRadius: "6px",
                    fontSize: "11px",
                  }}
                  formatter={(v: number) => [`${v * 100} beds`, "Capacity"]}
                />
                <defs>
                  <linearGradient id="bedGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={CHART_COLORS.violet} stopOpacity={0.3} />
                    <stop offset="95%" stopColor={CHART_COLORS.violet} stopOpacity={0} />
                  </linearGradient>
                </defs>
                <Area
                  type="monotone"
                  dataKey="beds"
                  stroke={CHART_COLORS.violet}
                  fill="url(#bedGrad)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-32 flex items-center justify-center">
              <div className="text-[10px] text-muted-foreground">Loading data...</div>
            </div>
          )}
        </div>
      </div>

      {/* Facility table */}
      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <div className="grid grid-cols-[2fr_1fr_1fr_80px] gap-2 px-4 py-2.5 bg-secondary/50 border-b border-border">
          {["Facility", "Region", "Desert Index", "Status"].map((h) => (
            <span key={h} className="text-[9px] font-semibold text-muted-foreground uppercase tracking-wider">
              {h}
            </span>
          ))}
        </div>
        {(facilityList?.items ?? []).map((f) => {
          const anomalyCount = (anomalies ?? []).filter((a) => a.facility_id === f.id).length;
          return (
            <button
              key={f.id}
              onClick={() => {
                selectFacility(f.id);
                setView("facilities");
              }}
              className="w-full grid grid-cols-[2fr_1fr_1fr_80px] gap-2 px-4 py-2.5 border-b border-border last:border-none hover:bg-secondary/30 transition-colors text-left"
            >
              <div>
                <p className="text-[11px] font-medium truncate">{f.name}</p>
                <p className="text-[10px] text-muted-foreground">{f.address_city}</p>
              </div>
              <p className="text-[10px] text-muted-foreground self-center truncate">
                {f.address_region}
              </p>
              <p className="text-[11px] font-mono self-center text-muted-foreground">—</p>
              <div className="self-center">
                {anomalyCount > 0 ? (
                  <Badge variant="danger">⚠ {anomalyCount} flag</Badge>
                ) : (
                  <Badge variant="success">✓ OK</Badge>
                )}
              </div>
            </button>
          );
        })}
        {!facilityList && (
          <div className="p-6 text-center text-[11px] text-muted-foreground">
            No facilities loaded. Run{" "}
            <code className="font-mono text-violet-400">python scripts/ingest_dataset.py</code>
          </div>
        )}
      </div>
    </div>
  );
}
