import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  AssessmentItem,
  AssessmentList,
  AssessmentWriteRequest,
  ProgressReportCreateRequest,
  ProgressReportItem,
  ProgressReportPage,
} from "@/types/progress";

export const ASSESSMENTS_QUERY_KEY = ["assessments"] as const;
export const PROGRESS_REPORTS_QUERY_KEY = ["progress-reports"] as const;
export const PROGRESS_REPORTS_PAGE_SIZE = 20;

// Danh sách điểm kiểm tra của lộ trình, bài cũ trước (FR-21)
export function useAssessments(roadmapId: string) {
  return useQuery({
    queryKey: [...ASSESSMENTS_QUERY_KEY, roadmapId],
    queryFn: async ({ signal }) => {
      const res = await apiClient.get<ApiResponse<AssessmentList>>(
        `/api/learning-roadmaps/${roadmapId}/assessments`,
        { signal }
      );
      return res.data.data;
    },
  });
}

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

// Báo cáo tiến độ mới nhất trước, kèm trạng thái lệch tiến độ hiện tại (FR-22, FR-23)
export function useProgressReports(roadmapId: string, page: number) {
  return useQuery({
    queryKey: [...PROGRESS_REPORTS_QUERY_KEY, roadmapId, page],
    queryFn: async ({ signal }) => {
      const res = await apiClient.get<ApiResponse<ProgressReportPage>>(
        `/api/learning-roadmaps/${roadmapId}/progress-reports`,
        { params: { page, pageSize: PROGRESS_REPORTS_PAGE_SIZE }, signal }
      );
      return res.data.data;
    },
    placeholderData: keepPreviousData,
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
