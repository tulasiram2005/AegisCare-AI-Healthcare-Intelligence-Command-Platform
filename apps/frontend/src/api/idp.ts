import { apiClient } from "./client";
import type { IDPRequest, IDPResponse, NGOQueryRequest, NGOQueryResponse } from "@/types/api";

export const idpApi = {
  parse: (request: IDPRequest) =>
    apiClient.post<IDPResponse>("/idp/parse", request).then((r) => r.data),

  query: (request: NGOQueryRequest) =>
    apiClient.post<NGOQueryResponse>("/idp/query", request).then((r) => r.data),
};
