import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  CreateRoadmapRequest,
  PlanItem,
  RoadmapDetail,
  RoadmapPage,
  RoadmapQueryParams,
  RoadmapResult,
  RoadmapWriteRequest,
} from "@/types/learning-roadmap";
import type { ApplicationPage } from "@/types/tutor-application";
import { TUTOR_APPLICATIONS_QUERY_KEY } from "../../applications/_lib/tutor-applications-api";

export const LEARNING_ROADMAPS_QUERY_KEY = ["learning-roadmaps"] as const;

export const myRoadmapsQueryKey = (params: RoadmapQueryParams) =>
  ["learning-roadmaps", "mine", params] as const;

export const roadmapDetailQueryKey = (id: string) => ["learning-roadmaps", id] as const;

// Phiếu Hired để chọn khi tạo lộ trình (SCR-TUT-07 [1], [2]); BR-11 giới hạn số phiếu này
const HIRED_APPLICATIONS_PARAMS = { status: "Hired", pageSize: 50 } as const;
export const hiredApplicationsQueryKey = ["tutor-applications", "mine", HIRED_APPLICATIONS_PARAMS] as const;

// Danh sách lộ trình của gia sư (FR-15)
export function useMyRoadmaps(params: RoadmapQueryParams) {
  return useQuery({
    queryKey: myRoadmapsQueryKey(params),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<RoadmapPage>>("/api/learning-roadmaps/mine", {
        params,
      });
      return res.data.data;
    },
    placeholderData: keepPreviousData,
  });
}

// Phiếu đã nhận dạy chính thức, kèm roadmapId để biết phiếu nào chưa lập lộ trình (BR-11)
export function useHiredApplications() {
  return useQuery({
    queryKey: hiredApplicationsQueryKey,
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ApplicationPage>>(
        "/api/tutor-applications/mine",
        { params: HIRED_APPLICATIONS_PARAMS }
      );
      return res.data.data;
    },
  });
}

// Chi tiết một lộ trình (SCR-TUT-08); 404 là kết quả bình thường nên không thử lại
export function useRoadmapDetail(id: string) {
  return useQuery({
    queryKey: roadmapDetailQueryKey(id),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<RoadmapDetail>>(`/api/learning-roadmaps/${id}`);
      return res.data.data;
    },
    retry: false,
  });
}

// Tạo lộ trình nháp từ phiếu Hired (FR-15, FR-16, FR-17)
export function useCreateRoadmap() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: CreateRoadmapRequest) => {
      const res = await apiClient.post<ApiResponse<RoadmapResult>>("/api/learning-roadmaps", body);
      return res.data.data;
    },
    // Phiếu vừa có roadmapId nên làm mới cả danh sách phiếu ứng tuyển
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: LEARNING_ROADMAPS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: TUTOR_APPLICATIONS_QUERY_KEY }),
      ]),
  });
}

// Sửa lộ trình nháp (FR-16, FR-17)
export function useUpdateRoadmap(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: RoadmapWriteRequest) => {
      const res = await apiClient.put<ApiResponse<RoadmapResult>>(
        `/api/learning-roadmaps/${id}`,
        body
      );
      return res.data.data;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: LEARNING_ROADMAPS_QUERY_KEY }),
  });
}

// Gửi lộ trình nháp cho phụ huynh duyệt (FR-15)
export function useSubmitRoadmap(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<ApiResponse<RoadmapResult>>(
        `/api/learning-roadmaps/${id}/submit`
      );
      return res.data.data;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: LEARNING_ROADMAPS_QUERY_KEY }),
  });
}

// Đánh dấu hoàn thành một tuần kế hoạch khi lộ trình Active (FR-17)
export function useSetPlanItemCompletion(roadmapId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ itemId, isDone }: { itemId: string; isDone: boolean }) => {
      const res = await apiClient.put<ApiResponse<PlanItem>>(
        `/api/learning-roadmaps/${roadmapId}/plan-items/${itemId}/completion`,
        { isDone }
      );
      return res.data.data;
    },
    onSuccess: (item) => {
      if (!item) return;
      queryClient.setQueryData<RoadmapDetail>(roadmapDetailQueryKey(roadmapId), (old) =>
        old
          ? { ...old, planItems: old.planItems.map((p) => (p.id === item.id ? item : p)) }
          : old
      );
    },
    // Đánh dấu tuần làm đổi trạng thái lệch tiến độ (FR-23) ở tab Điểm số & Tiến độ
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: LEARNING_ROADMAPS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: ["progress-reports", roadmapId] }),
      ]),
  });
}
