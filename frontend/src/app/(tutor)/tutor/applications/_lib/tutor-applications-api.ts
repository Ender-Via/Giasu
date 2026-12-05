import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  ApplicationDetail,
  ApplicationPage,
  ApplicationQueryParams,
  ApplicationResult,
  ApplyRequest,
  OpenConversationResponse,
} from "@/types/tutor-application";
import type { TutorRequestPublicResponse } from "@/types/tutor-job";
import {
  SAVED_TUTOR_REQUESTS_QUERY_KEY,
  TUTOR_REQUESTS_QUERY_KEY,
  tutorJobDetailQueryKey,
} from "../../jobs/_lib/tutor-jobs-api";
import { TUTOR_PROFILES_QUERY_KEY } from "../../profiles/_lib/tutor-profiles-api";

export const TUTOR_APPLICATIONS_QUERY_KEY = ["tutor-applications"] as const;

export const myApplicationsQueryKey = (params: ApplicationQueryParams) =>
  ["tutor-applications", "mine", params] as const;

export const applicationDetailQueryKey = (id: string) => ["tutor-applications", id] as const;

// Danh sách phiếu ứng tuyển của gia sư (FR-09)
export function useMyApplications(params: ApplicationQueryParams) {
  return useQuery({
    queryKey: myApplicationsQueryKey(params),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ApplicationPage>>(
        "/api/tutor-applications/mine",
        { params }
      );
      return res.data.data;
    },
    placeholderData: keepPreviousData,
  });
}

// Chi tiết một phiếu ứng tuyển, gồm lời giới thiệu đã gửi (FR-09)
export function useApplicationDetail(id: string | null) {
  return useQuery({
    queryKey: applicationDetailQueryKey(id ?? ""),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ApplicationDetail>>(
        `/api/tutor-applications/${id}`
      );
      return res.data.data;
    },
    enabled: id !== null,
    retry: false,
  });
}

// Gửi phiếu ứng tuyển (FR-09): cập nhật hasOpenApplication và làm mới dữ liệu liên quan
export function useApplyToJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: ApplyRequest) => {
      const res = await apiClient.post<ApiResponse<ApplicationResult>>(
        "/api/tutor-applications",
        body
      );
      return res.data.data;
    },
    onSuccess: (_data, variables) => {
      queryClient.setQueryData<TutorRequestPublicResponse>(
        tutorJobDetailQueryKey(variables.requestId),
        (old) => (old ? { ...old, hasOpenApplication: true } : old)
      );
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: TUTOR_APPLICATIONS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: TUTOR_REQUESTS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: SAVED_TUTOR_REQUESTS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: TUTOR_PROFILES_QUERY_KEY }),
      ]),
  });
}

// Rút phiếu ứng tuyển (FR-10)
export function useWithdrawApplication() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (applicationId: string) => {
      const res = await apiClient.post<ApiResponse<ApplicationResult>>(
        `/api/tutor-applications/${applicationId}/withdraw`
      );
      return res.data.data;
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: TUTOR_APPLICATIONS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: TUTOR_REQUESTS_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: SAVED_TUTOR_REQUESTS_QUERY_KEY }),
      ]),
  });
}

// Mở/tạo hội thoại từ phiếu ứng tuyển (SCR-TUT-06 hành vi 3; FR-14, S05-01).
// BE trả 409 nếu phiếu còn Pending hoặc đã đóng mà chưa có hội thoại.
export function useStartConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (applicationId: string) => {
      const res = await apiClient.post<ApiResponse<OpenConversationResponse>>("/api/conversations", {
        applicationId,
      });
      return res.data.data;
    },
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: TUTOR_APPLICATIONS_QUERY_KEY }),
  });
}
