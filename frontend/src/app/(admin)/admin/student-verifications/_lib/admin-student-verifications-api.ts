import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type {
  AdminStudentVerificationDetail,
  AdminStudentVerificationListItem,
  AdminStudentVerificationListParams,
  AdminStudentVerificationPage,
  RejectStudentVerificationRequest,
} from "@/types/student-verification";

export const ADMIN_STUDENT_VERIFICATIONS_QUERY_KEY = [
  "student-verifications",
  "admin",
] as const;

export function useAdminStudentVerifications(
  params: AdminStudentVerificationListParams
) {
  return useQuery<AdminStudentVerificationPage>({
    queryKey: [...ADMIN_STUDENT_VERIFICATIONS_QUERY_KEY, params],
    queryFn: async () => {
      const response = await apiClient.get<
        ApiResponse<AdminStudentVerificationPage>
      >("/api/student-verifications", {
        params,
      });

      if (!response.data.data) {
        throw new Error(
          response.data.message || "Không thể tải danh sách xác thực."
        );
      }

      return response.data.data;
    },
  });
}

export function useAdminStudentVerificationDetail(
  verificationId: string | null
) {
  return useQuery<AdminStudentVerificationDetail>({
    queryKey: [
      ...ADMIN_STUDENT_VERIFICATIONS_QUERY_KEY,
      "detail",
      verificationId,
    ],
    queryFn: async () => {
      const response = await apiClient.get<
        ApiResponse<AdminStudentVerificationDetail>
      >(`/api/student-verifications/${verificationId}`);

      if (!response.data.data) {
        throw new Error(
          response.data.message || "Không thể tải chi tiết xác thực."
        );
      }

      return response.data.data;
    },
    enabled: Boolean(verificationId),
  });
}

export function useApproveStudentVerification() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (verificationId: string) => {
      const response = await apiClient.post<
        ApiResponse<AdminStudentVerificationListItem>
      >(`/api/student-verifications/${verificationId}/approve`);

      if (!response.data.data) {
        throw new Error(
          response.data.message || "Không thể duyệt yêu cầu xác thực."
        );
      }

      return response.data.data;
    },
    onSettled: () => {
      void queryClient.invalidateQueries({
        queryKey: ADMIN_STUDENT_VERIFICATIONS_QUERY_KEY,
      });
      void queryClient.invalidateQueries({
        queryKey: ["tutor-profiles"],
      });
      void queryClient.invalidateQueries({
        queryKey: NOTIFICATIONS_QUERY_KEY,
      });
    },
  });
}

export function useRejectStudentVerification() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      verificationId,
      body,
    }: {
      verificationId: string;
      body: RejectStudentVerificationRequest;
    }) => {
      const response = await apiClient.post<
        ApiResponse<AdminStudentVerificationListItem>
      >(`/api/student-verifications/${verificationId}/reject`, body);

      if (!response.data.data) {
        throw new Error(
          response.data.message || "Không thể từ chối yêu cầu xác thực."
        );
      }

      return response.data.data;
    },
    onSettled: () => {
      void queryClient.invalidateQueries({
        queryKey: ADMIN_STUDENT_VERIFICATIONS_QUERY_KEY,
      });
      void queryClient.invalidateQueries({
        queryKey: ["tutor-profiles"],
      });
      void queryClient.invalidateQueries({
        queryKey: NOTIFICATIONS_QUERY_KEY,
      });
    },
  });
}