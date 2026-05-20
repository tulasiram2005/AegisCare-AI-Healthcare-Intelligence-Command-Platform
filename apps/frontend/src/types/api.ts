/**
 * Shared TypeScript types — mirror the Pydantic schemas from the backend.
 * Single source of truth for API contracts on the frontend.
 */

export interface FacilityListItem {
  id: string;
  name: string;
  facility_type: string;
  address_region: string | null;
  address_city: string | null;
  latitude: number | null;
  longitude: number | null;
  specialties: string[];
  capacity_beds: number | null;
  number_doctors: number | null;
}

export interface FacilityListResponse {
  items: FacilityListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface FacilityRead extends FacilityListItem {
  operator_type: string | null;
  description: string | null;
  year_established: number | null;
  procedures: string[];
  equipment: string[];
  capabilities: string[];
  raw_text: string | null;
  created_at: string;
  updated_at: string;
}

export interface CitationItem {
  row_id: string | null;
  source_text: string;
  relevance_score: number;
  agent_step: string | null;
  facility?: string;
  region?: string;
  chunk_type?: string;
}

export interface ReasoningStep {
  step: number;
  agent: string;
  action: string;
  input_summary: string;
  output_summary: string;
  citations: CitationItem[];
  confidence: number | null;
  timestamp_ms: number | null;
}

export interface IDPRequest {
  raw_text: string;
  facility_id?: string;
  facility_name?: string;
  region?: string;
  save_result?: boolean;
}

export interface IDPResponse {
  facility_id: string | null;
  extracted_specialties: string[];
  extracted_procedures: string[];
  extracted_equipment: string[];
  extracted_capabilities: string[];
  confidence_score: number;
  anomaly_risk_score: number;
  validation_flags: string[];
  reasoning_trace: ReasoningStep[];
  citations: CitationItem[];
  mlflow_run_id: string | null;
  processing_time_ms: number;
}

export interface AnomalyRead {
  id: string;
  facility_id: string;
  facility_name: string | null;
  anomaly_type: string;
  severity: "low" | "medium" | "high" | "critical";
  confidence: number;
  description: string;
  evidence: string[];
  reasoning: string | null;
  reviewed: boolean;
  detected_at: string;
}

export interface DesertScoreRead {
  id: string;
  facility_id: string | null;
  region: string;
  overall_desert_index: number;
  emergency_readiness_score: number | null;
  specialty_coverage_score: number | null;
  infrastructure_score: number | null;
  geographic_accessibility_score: number | null;
  missing_specialties: string[];
  nearest_referral_km: number | null;
  population_served: number | null;
  evidence: string[];
  computed_at: string;
}

export interface RegionSummary {
  region: string;
  facility_count: number;
  total_beds: number | null;
  total_doctors: number | null;
  desert_index: number | null;
  emergency_readiness: number | null;
  top_specialties: string[];
  anomaly_count: number;
  critical_gaps: string[];
}

export interface GeoFeature {
  type: "Feature";
  geometry: { type: "Point"; coordinates: [number, number] };
  properties: {
    id: string;
    name: string;
    facility_type: string;
    region: string | null;
    city: string | null;
    beds: number | null;
    doctors: number | null;
  };
}

export interface GeoFacilitiesResponse {
  type: "FeatureCollection";
  features: GeoFeature[];
}

export interface NGOQueryRequest {
  query: string;
  region_filter?: string;
  include_citations?: boolean;
  max_recommendations?: number;
}

export interface NGORecommendation {
  rank: number;
  action: string;
  target_region: string;
  rationale: string;
  expected_impact: string;
  priority: "critical" | "high" | "medium" | "low";
  supporting_evidence: CitationItem[];
  confidence: number;
}

export interface NGOQueryResponse {
  query: string;
  summary: string;
  recommendations: NGORecommendation[];
  reasoning_trace: ReasoningStep[];
  citations: CitationItem[];
  processing_time_ms: number;
}
