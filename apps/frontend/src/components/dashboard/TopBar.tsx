"use client";

import { useAppStore } from "@/stores/appStore";
import { cn } from "@/lib/utils";
import { Activity, Database, Map, Cpu, Server } from "lucide-react";

const navItems = [
  { id: "dashboard", label: "Command Center" },
  { id: "map", label: "Desert Map" },
  { id: "idp", label: "IDP Agent" },
  { id: "agents", label: "Agent Trace" },
  { id: "facilities", label: "Facilities" },
] as const;

export function TopBar() {
  const { activeView, setView } = useAppStore();

  return (
    <header className="h-11 bg-card border-b border-border flex items-center px-4 gap-4 z-50 shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-2 mr-2">
        <div className="w-2 h-2 rounded-full bg-violet-500 animate-pulse shadow-[0_0_8px_rgba(108,99,255,0.6)]" />
        <span className="text-sm font-bold tracking-tight text-foreground">MedIntel OS</span>
      </div>

      {/* Nav */}
      <nav className="flex gap-0.5">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => setView(item.id as any)}
            className={cn(
              "px-3 py-1.5 rounded-md text-[11px] font-medium transition-all duration-150",
              activeView === item.id
                ? "bg-secondary text-foreground"
                : "text-muted-foreground hover:text-foreground hover:bg-secondary/50"
            )}
          >
            {item.label}
          </button>
        ))}
      </nav>

      {/* Status */}
      <div className="ml-auto flex items-center gap-2">
        <div className="flex items-center gap-1.5 bg-teal-500/10 border border-teal-500/20 rounded-full px-3 py-1 text-[10px] text-teal-400">
          <span className="w-1.5 h-1.5 rounded-full bg-teal-400 animate-pulse" />
          5 Agents Live
        </div>
        <div className="text-[10px] text-muted-foreground bg-secondary border border-border rounded-full px-3 py-1">
          Ghana · 2024
        </div>
        <div className="text-[10px] text-muted-foreground bg-secondary border border-border rounded-full px-3 py-1">
          Virtue Foundation
        </div>
      </div>
    </header>
  );
}
