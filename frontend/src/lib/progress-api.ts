import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { unwrap } from "@/lib/api-response";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type { AssessmentList, ProgressReportPage } from "@/types/progress";

export const ASSESSMENTS_QUERY_KEY = ["assessments"] as const;
export const PROGRESS_REPORTS_QUERY_KEY = ["progress-reports"] as const;
export const PROGRESS_REPORTS_PAGE_SIZE = 20;

export function useAssessments(roadmapId: string) {
  return useQuery({
    queryKey: [...ASSESSMENTS_QUERY_KEY, roadmapId],
    queryFn: ({ signal }) =>
      unwrap(apiClient.get<ApiResponse<AssessmentList>>(
        `/api/learning-roadmaps/${roadmapId}/assessments`,
        { signal },
      )),
    retry: false,
  });
}

export function useProgressReports(roadmapId: string, page: number) {
  return useQuery({
    queryKey: [...PROGRESS_REPORTS_QUERY_KEY, roadmapId, page],
    queryFn: ({ signal }) =>
      unwrap(apiClient.get<ApiResponse<ProgressReportPage>>(
        `/api/learning-roadmaps/${roadmapId}/progress-reports`,
        { params: { page, pageSize: PROGRESS_REPORTS_PAGE_SIZE }, signal },
      )),
    placeholderData: keepPreviousData,
    retry: false,
  });
}
