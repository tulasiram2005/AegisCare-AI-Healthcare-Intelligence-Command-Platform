/**
 * Zustand global store — UI state, selected facility, active view.
 */
import { create } from "zustand";
import type { FacilityRead, IDPResponse, NGOQueryResponse } from "@/types/api";

type View = "dashboard" | "map" | "idp" | "agents" | "facilities";

interface AppState {
  activeView: View;
  selectedFacilityId: string | null;
  selectedFacility: FacilityRead | null;
  lastIDPResult: IDPResponse | null;
  lastNGOResponse: NGOQueryResponse | null;
  globalRegionFilter: string | null;
  sidebarCollapsed: boolean;

  setView: (view: View) => void;
  selectFacility: (id: string | null, data?: FacilityRead) => void;
  setIDPResult: (result: IDPResponse) => void;
  setNGOResponse: (result: NGOQueryResponse) => void;
  setRegionFilter: (region: string | null) => void;
  toggleSidebar: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  activeView: "dashboard",
  selectedFacilityId: null,
  selectedFacility: null,
  lastIDPResult: null,
  lastNGOResponse: null,
  globalRegionFilter: null,
  sidebarCollapsed: false,

  setView: (view) => set({ activeView: view }),
  selectFacility: (id, data) =>
    set({ selectedFacilityId: id, selectedFacility: data ?? null }),
  setIDPResult: (result) => set({ lastIDPResult: result }),
  setNGOResponse: (result) => set({ lastNGOResponse: result }),
  setRegionFilter: (region) => set({ globalRegionFilter: region }),
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
}));
