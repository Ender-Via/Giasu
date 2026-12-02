import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  SavedRequestPage,
  SearchPage,
  TutorRequestPublicResponse,
  TutorRequestSearchParams,
} from "@/types/tutor-job";

export const TUTOR_REQUESTS_QUERY_KEY = ["tutor-requests"] as const;
export const SAVED_TUTOR_REQUESTS_QUERY_KEY = ["saved-tutor-requests"] as const;

export const tutorRequestsSearchQueryKey = (params: TutorRequestSearchParams) =>
  ["tutor-requests", "search", params] as const;

export const tutorJobDetailQueryKey = (id: string) => ["tutor-requests", id] as const;

export const savedTutorRequestsQueryKey = (page: number, pageSize: number) =>
  ["saved-tutor-requests", { page, pageSize }] as const;

// Tìm kiếm tin đang tuyển (FR-07, FR-08). 400 do bộ lọc không thử lại (frontend-conventions.md §3.3).
export function useSearchTutorJobs(params: TutorRequestSearchParams, enabled: boolean = true) {
  return useQuery({
    queryKey: tutorRequestsSearchQueryKey(params),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<SearchPage>>("/api/tutor-requests/search", {
        params,
      });
      return res.data.data;
    },
    enabled,
    placeholderData: keepPreviousData,
    retry: false,
  });
}

// Chi tiết tin dành cho Gia sư (FR-07, FR-08). 404 là kết quả bình thường nên không thử lại.
export function useTutorJobDetail(id: string) {
  return useQuery({
    queryKey: tutorJobDetailQueryKey(id),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<TutorRequestPublicResponse>>(
        `/api/tutor-requests/${id}`
      );
      return res.data.data;
    },
    retry: false,
  });
}

// Danh sách tin đã lưu (FR-34)
export function useSavedTutorJobs(page: number, pageSize: number = 20, enabled: boolean = true) {
  return useQuery({
    queryKey: savedTutorRequestsQueryKey(page, pageSize),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<SavedRequestPage>>("/api/saved-tutor-requests", {
        params: { page, pageSize },
      });
      return res.data.data;
    },
    enabled,
    placeholderData: keepPreviousData,
  });
}

function useToggleSavedHelper() {
  const queryClient = useQueryClient();

  const updateCachedSaveState = (requestId: string, isSaved: boolean) => {
    queryClient.setQueriesData<SearchPage>(
      { queryKey: ["tutor-requests", "search"] },
      (old) =>
        old
          ? {
              ...old,
              items: old.items.map((item) =>
                item.id === requestId ? { ...item, isSaved } : item
              ),
            }
          : old
    );
    queryClient.setQueryData<TutorRequestPublicResponse>(
      tutorJobDetailQueryKey(requestId),
      (old) => (old ? { ...old, isSaved } : old)
    );
  };

  const invalidateBoth = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: TUTOR_REQUESTS_QUERY_KEY }),
      queryClient.invalidateQueries({ queryKey: SAVED_TUTOR_REQUESTS_QUERY_KEY }),
    ]);

  return { updateCachedSaveState, invalidateBoth };
}

// Lưu tin để xem sau (FR-34): bấm là ghi, cập nhật ngay trên thẻ rồi làm mới cả hai danh sách
export function useSaveTutorJob() {
  const { updateCachedSaveState, invalidateBoth } = useToggleSavedHelper();
  return useMutation({
    mutationFn: async (requestId: string) => {
      await apiClient.put<ApiResponse<null>>(`/api/saved-tutor-requests/${requestId}`);
      return requestId;
    },
    onSuccess: (requestId) => {
      updateCachedSaveState(requestId, true);
    },
    onSettled: invalidateBoth,
  });
}

// Bỏ lưu tin (FR-34)
export function useUnsaveTutorJob() {
  const { updateCachedSaveState, invalidateBoth } = useToggleSavedHelper();
  return useMutation({
    mutationFn: async (requestId: string) => {
      await apiClient.delete<ApiResponse<null>>(`/api/saved-tutor-requests/${requestId}`);
      return requestId;
    },
    onSuccess: (requestId) => {
      updateCachedSaveState(requestId, false);
    },
    onSettled: invalidateBoth,
  });
}
