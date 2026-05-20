import { apiClient } from "./client";
import type {
  FacilityListResponse, FacilityRead, AnomalyRead, DesertScoreRead,
  RegionSummary, GeoFacilitiesResponse,
} from "@/types/api";

export const facilitiesApi = {
  list: (params?: {
    region?: string;
    facility_type?: string;
    page?: number;
    page_size?: number;
  }) => apiClient.get<FacilityListResponse>("/facilities/", { params }).then((r) => r.data),

  get: (id: string) =>
    apiClient.get<FacilityRead>(`/facilities/${id}`).then((r) => r.data),

  anomalies: (id: string) =>
    apiClient.get<AnomalyRead[]>(`/facilities/${id}/anomalies`).then((r) => r.data),

  desertScores: (id: string) =>
    apiClient.get<DesertScoreRead[]>(`/facilities/${id}/desert-score`).then((r) => r.data),
};

export const analyticsApi = {
  regions: () =>
    apiClient.get<RegionSummary[]>("/analytics/regions").then((r) => r.data),

  deserts: (params?: { min_index?: number; region?: string }) =>
    apiClient.get<DesertScoreRead[]>("/analytics/deserts", { params }).then((r) => r.data),

  anomalyFeed: (params?: { severity?: string; reviewed?: boolean }) =>
    apiClient.get<AnomalyRead[]>("/analytics/anomalies", { params }).then((r) => r.data),

  geoFacilities: (region?: string) =>
    apiClient.get<GeoFacilitiesResponse>("/analytics/geo-facilities", {
      params: region ? { region } : undefined,
    }).then((r) => r.data),

  specialtyDistribution: () =>
    apiClient.get<Record<string, Record<string, number>>>("/analytics/specialty-distribution")
      .then((r) => r.data),

  reviewAnomaly: (id: string, outcome: string, note?: string) =>
    apiClient.patch(`/analytics/anomalies/${id}/review`, null, {
      params: { outcome, note },
    }).then((r) => r.data),
};
