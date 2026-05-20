"use client";

import { useAppStore } from "@/stores/appStore";
import { TopBar } from "./TopBar";
import { Sidebar } from "./Sidebar";
import { CommandCenter } from "./CommandCenter";
import { IDPView } from "@/components/idp/IDPView";
import { AgentTraceView } from "@/components/agents/AgentTraceView";
import { FacilityExplorer } from "@/components/facilities/FacilityExplorer";
import { NGOPlannerPanel } from "./NGOPlannerPanel";
import { cn } from "@/lib/utils";

export function DashboardLayout() {
  const { activeView, sidebarCollapsed } = useAppStore();

  const views: Record<string, React.ReactNode> = {
    dashboard: <CommandCenter />,
    idp: <IDPView />,
    agents: <AgentTraceView />,
    facilities: <FacilityExplorer />,
  };

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-background">
      <TopBar />
      <div className="flex flex-1 overflow-hidden">
        <Sidebar />
        <main
          className={cn(
            "flex-1 overflow-y-auto transition-all duration-200",
            sidebarCollapsed ? "ml-0" : ""
          )}
        >
          {views[activeView] ?? <CommandCenter />}
        </main>
        <NGOPlannerPanel />
      </div>
    </div>
  );
}
