import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type {
  AdminJobReviewDetail,
  AdminJobReviewItem,
  AdminJobReviewPage,
  AdminJobReviewStatus,
} from "@/types/admin-review";

export const ADMIN_JOBS_QUERY_KEY = ["tutor-requests"] as const;

export function useAdminJobs(params: { status: AdminJobReviewStatus; page: number; pageSize: number }) {
  return useQuery({
    queryKey: [...ADMIN_JOBS_QUERY_KEY, "admin", params],
    queryFn: async () => {
      const response = await apiClient.get<ApiResponse<AdminJobReviewPage>>("/api/tutor-requests", { params });
      if (!response.data.data) throw new Error(response.data.message || "Không thể tải danh sách tin.");
      return response.data.data;
    },
  });
}

export function useAdminJobDetail(id: string | null) {
  return useQuery({
    queryKey: [...ADMIN_JOBS_QUERY_KEY, "admin-detail", id],
    enabled: Boolean(id),
    queryFn: async () => {
      const response = await apiClient.get<ApiResponse<AdminJobReviewDetail>>(`/api/tutor-requests/${id}`);
      if (!response.data.data) throw new Error(response.data.message || "Không thể tải chi tiết tin.");
      return response.data.data;
    },
  });
}

function useReviewMutation(action: "approve" | "reject") {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id: string; body: { reason?: string; expectedUpdatedAtUtc: string } }) => {
      const response = await apiClient.post<ApiResponse<AdminJobReviewItem>>(
        `/api/tutor-requests/${id}/${action}`,
        body
      );
      if (!response.data.data) throw new Error(response.data.message || "Không thể xử lý tin.");
      return response.data.data;
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ADMIN_JOBS_QUERY_KEY });
      void client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
    },
  });
}

export function useApproveJob() {
  return useReviewMutation("approve");
}

export function useRejectJob() {
  return useReviewMutation("reject");
}
