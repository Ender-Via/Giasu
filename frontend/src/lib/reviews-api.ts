// Hook gọi API đánh giá theo lộ trình (FR-27). Gia sư và phụ huynh dùng chung nên đặt ở src/lib
// (frontend-conventions.md §1).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { unwrap } from "@/lib/api-response";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  CreateReviewRequest,
  MyReputationResponse,
  ReplyReviewRequest,
  ReviewResponse,
  RoadmapReviewsResponse,
} from "@/types/review";

// Cùng tiền tố với chi tiết lộ trình: làm mới ["learning-roadmaps"] là trúng cả khối đánh giá lẫn
// điểm uy tín bên kia ở đầu trang (frontend-conventions.md §3.1, §3.2)
const LEARNING_ROADMAPS_QUERY_KEY = ["learning-roadmaps"] as const;
export const roadmapReviewsQueryKey = (roadmapId: string) =>
  ["learning-roadmaps", roadmapId, "reviews"] as const;

const EMPTY_REVIEWS: RoadmapReviewsResponse = { canReview: false, myReview: null, receivedReview: null };

// Chỉ gọi khi lộ trình Active hoặc Ended; Draft, PendingParent không có khối Đánh giá
export function useRoadmapReviews(roadmapId: string, enabled: boolean) {
  return useQuery({
    queryKey: roadmapReviewsQueryKey(roadmapId),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<RoadmapReviewsResponse>>(
        `/api/learning-roadmaps/${roadmapId}/reviews`
      );
      return res.data.data ?? EMPTY_REVIEWS;
    },
    enabled,
  });
}

export function useMyReputation(userId: string | undefined) {
  return useQuery({
    queryKey: ["reputation", "me", userId],
    queryFn: ({ signal }) =>
      unwrap(apiClient.get<ApiResponse<MyReputationResponse>>("/api/reputation/me", { signal })),
    enabled: Boolean(userId),
    retry: false,
  });
}

export function useCreateReview(roadmapId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: CreateReviewRequest) => {
      const res = await apiClient.post<ApiResponse<ReviewResponse>>(
        `/api/learning-roadmaps/${roadmapId}/reviews`,
        body
      );
      return res.data.data;
    },
    // 409 (đã đánh giá, chưa có buổi hoàn thành) cũng làm mới để canReview đúng với server
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: LEARNING_ROADMAPS_QUERY_KEY });
    },
  });
}

export function useReplyReview(reviewId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: ReplyReviewRequest) => {
      const res = await apiClient.post<ApiResponse<ReviewResponse>>(
        `/api/reviews/${reviewId}/reply`,
        body
      );
      return res.data.data;
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: LEARNING_ROADMAPS_QUERY_KEY });
    },
  });
}
