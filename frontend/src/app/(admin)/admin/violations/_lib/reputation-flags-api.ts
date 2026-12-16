import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { unwrap } from "@/lib/api-response";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type { ReviewResponse } from "@/types/review";
import type {
  ReputationFlagItem,
  ReputationFlagPage,
  ReputationFlagStatus,
} from "@/types/reputation-flag";

const FLAGS = "reputation-flags";
const FLAG_API = "/api/reputation-flags";
export const FLAG_PAGE_SIZE = 20;
export const FLAG_REVIEW_PAGE_SIZE = 10;

export function useReputationFlags(status: ReputationFlagStatus, page: number, pageSize = FLAG_PAGE_SIZE) {
  return useQuery({
    queryKey: [FLAGS, "list", status, page, pageSize],
    queryFn: ({ signal }) => unwrap(apiClient.get<ApiResponse<ReputationFlagPage<ReputationFlagItem>>>(
      FLAG_API,
      { params: { status, page, pageSize }, signal },
    )),
    placeholderData: (previous, query) => query?.queryKey[2] === status ? previous : undefined,
    retry: false,
  });
}

export function useFlagReviews(id: string, page: number) {
  return useQuery({
    queryKey: [FLAGS, id, "reviews", page],
    queryFn: ({ signal }) => unwrap(apiClient.get<ApiResponse<ReputationFlagPage<ReviewResponse>>>(
      `${FLAG_API}/${id}/reviews`,
      { params: { page, pageSize: FLAG_REVIEW_PAGE_SIZE }, signal },
    )),
    placeholderData: (previous, query) => query?.queryKey[1] === id ? previous : undefined,
    retry: false,
  });
}

export function useHandleReputationFlag(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (note: string) => unwrap(apiClient.post<ApiResponse<ReputationFlagItem>>(
      `${FLAG_API}/${id}/handle`,
      { note },
    )),
    onSettled: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: [FLAGS] }),
        client.invalidateQueries({ queryKey: ["admin-dashboard"] }),
      ]);
    },
  });
}
