import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type {
  AdminTutorReviewDetail,
  AdminTutorReviewItem,
  AdminTutorReviewPage,
  AdminTutorReviewStatus,
  RejectReviewRequest,
} from "@/types/admin-review";

export const ADMIN_TUTOR_PROFILES_QUERY_KEY = ["tutor-profiles"] as const;

export function useAdminTutorProfiles(params: {
  status: AdminTutorReviewStatus;
  page: number;
  pageSize: number;
}) {
  return useQuery({
    queryKey: [...ADMIN_TUTOR_PROFILES_QUERY_KEY, "admin", params],
    queryFn: async () => {
      const response = await apiClient.get<ApiResponse<AdminTutorReviewPage>>(
        "/api/tutor-profiles",
        { params }
      );
      if (!response.data.data) throw new Error(response.data.message || "Không thể tải danh sách hồ sơ.");
      return response.data.data;
    },
  });
}

export function useAdminTutorProfileDetail(id: string | null) {
  return useQuery({
    queryKey: [...ADMIN_TUTOR_PROFILES_QUERY_KEY, "admin-detail", id],
    enabled: Boolean(id),
    queryFn: async () => {
      const response = await apiClient.get<ApiResponse<AdminTutorReviewDetail>>(
        `/api/tutor-profiles/${id}`
      );
      if (!response.data.data) throw new Error(response.data.message || "Không thể tải chi tiết hồ sơ.");
      return response.data.data;
    },
  });
}

function useReviewMutation(action: "approve" | "reject") {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id: string; body?: RejectReviewRequest }) => {
      const response = await apiClient.post<ApiResponse<AdminTutorReviewItem>>(
        `/api/tutor-profiles/${id}/${action}`,
        body
      );
      if (!response.data.data) throw new Error(response.data.message || "Không thể xử lý hồ sơ.");
      return response.data.data;
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ADMIN_TUTOR_PROFILES_QUERY_KEY });
      void client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
    },
  });
}

export function useApproveTutorProfile() {
  return useReviewMutation("approve");
}

export function useRejectTutorProfile() {
  return useReviewMutation("reject");
}
