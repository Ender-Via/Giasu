import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type { RoadmapResult } from "@/types/learning-roadmap";

// Gia sư hoặc phụ huynh kết thúc lộ trình đang học (FR-15)
export function useEndRoadmap(roadmapId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<ApiResponse<RoadmapResult>>(
        `/api/learning-roadmaps/${roadmapId}/end`
      );
      return res.data.data;
    },
    // Không chờ tải lại: nút biến mất khi lộ trình sang Ended, chờ sẽ mất thông báo thành công
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["learning-roadmaps"] });
      void queryClient.invalidateQueries({ queryKey: ["class-sessions", roadmapId] });
      void queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
    },
  });
}
