import { useMutation } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type { RoadmapWriteRequest } from "@/types/learning-roadmap";
import type { ProgressReportCreateRequest } from "@/types/progress";

export type SuggestedPlan = Pick<RoadmapWriteRequest, "goal" | "planItems">;

interface SuggestPlanRequest {
  applicationId: string;
  weeks: number;
  notes?: string;
  instruction?: string;
  draft?: SuggestedPlan;
}

// AI chỉ trả bản nháp, không thay đổi dữ liệu máy chủ hoặc tự thử lại khi lỗi.
export function useSuggestPlan() {
  return useMutation({
    retry: false,
    gcTime: 0,
    mutationFn: async (body: SuggestPlanRequest) => {
      const res = await apiClient.post<ApiResponse<SuggestedPlan>>(
        "/api/learning-roadmaps/suggest", body, { timeout: 20000 }
      );
      return res.data.data;
    },
  });
}

export function useSuggestComment(roadmapId: string) {
  return useMutation({
    retry: false,
    gcTime: 0,
    mutationFn: async (period: Pick<ProgressReportCreateRequest, "periodStart" | "periodEnd">) => {
      const res = await apiClient.post<ApiResponse<{ tutorComment: string }>>(
        `/api/learning-roadmaps/${roadmapId}/progress-reports/suggest-comment`,
        period, { timeout: 20000 }
      );
      return res.data.data?.tutorComment;
    },
  });
}
