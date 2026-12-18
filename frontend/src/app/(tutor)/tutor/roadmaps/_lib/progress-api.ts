import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { ASSESSMENTS_QUERY_KEY, PROGRESS_REPORTS_QUERY_KEY } from "@/lib/progress-api";
import type { ApiResponse } from "@/types/auth";
import type {
  AssessmentItem,
  AssessmentWriteRequest,
  ProgressReportCreateRequest,
  ProgressReportItem,
} from "@/types/progress";

// Nhập mới (assessmentId = null) hoặc sửa điểm một bài kiểm tra (FR-21)
export function useSaveAssessment(roadmapId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ assessmentId, body }: { assessmentId: string | null; body: AssessmentWriteRequest }) => {
      const res = assessmentId
        ? await apiClient.put<ApiResponse<AssessmentItem>>(`/api/assessments/${assessmentId}`, body)
        : await apiClient.post<ApiResponse<AssessmentItem>>(
            `/api/learning-roadmaps/${roadmapId}/assessments`,
            body
          );
      return res.data.data;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: [...ASSESSMENTS_QUERY_KEY, roadmapId] }),
  });
}

// Gia sư tạo báo cáo tiến độ theo khoảng ngày; server tự tính số liệu (FR-22, D35)
export function useCreateProgressReport(roadmapId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: ProgressReportCreateRequest) => {
      const res = await apiClient.post<ApiResponse<ProgressReportItem>>(
        `/api/learning-roadmaps/${roadmapId}/progress-reports`,
        body
      );
      return res.data.data;
    },
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [...PROGRESS_REPORTS_QUERY_KEY, roadmapId] }),
  });
}
