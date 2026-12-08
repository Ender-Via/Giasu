import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import { unwrap } from "../../_lib/api-response";
export const isRoadmapId = (id: string) =>
  /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id);
import type { RoadmapStatus, RoadmapPage, RoadmapDetail } from "@/types/learning-roadmap";
export function useRoadmaps(status: RoadmapStatus | "", page: number) {
  return useQuery({
    queryKey: ["learning-roadmaps", "mine", status, page],
    placeholderData: (previous, query) => query?.queryKey[2] === status ? keepPreviousData(previous) : undefined,
    queryFn: () =>
      unwrap(
        apiClient.get<ApiResponse<RoadmapPage>>("/api/learning-roadmaps/mine", {
          params: { status: status || undefined, page, pageSize: 20 },
        }),
      ),
  });
}
export function useRoadmap(id: string) {
  return useQuery({
    queryKey: ["learning-roadmaps", "detail", id],
    queryFn: () =>
      unwrap(
        apiClient.get<ApiResponse<RoadmapDetail>>("/api/learning-roadmaps/" + id),
      ),
    enabled: isRoadmapId(id),
    retry: false,
  });
}
export function useDecision(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ feedback }: { feedback?: string }) =>
      unwrap(
        apiClient.post<
          ApiResponse<{
            id: string;
            status: RoadmapStatus;
          }>
        >(
          "/api/learning-roadmaps/" +
            id +
            (feedback === undefined ? "/approve" : "/request-changes"),
          feedback === undefined ? undefined : { feedback },
        ),
      ),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ["learning-roadmaps"] });
      void client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
    },
  });
}
