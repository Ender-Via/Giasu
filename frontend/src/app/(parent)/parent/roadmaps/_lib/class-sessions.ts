import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import { PROGRESS_REPORTS_QUERY_KEY } from "@/lib/progress-api";
import type { ApiResponse } from "@/types/auth";
import type {
  ClassSessionPage, ProposeRescheduleRequest, RescheduleOutcome, SessionStatus,
} from "@/types/class-session";
import { unwrap } from "../../_lib/api-response";

export const SESSION_PAGE_SIZE = 20;

export type SessionAction =
  | { kind: "confirm"; id: string }
  | { kind: "dispute"; id: string; reason: string }
  | ({ kind: "propose"; id: string } & ProposeRescheduleRequest)
  | { kind: "accept" | "reject"; id: string };

export function useClassSessions(roadmapId: string, status: SessionStatus | "", page: number) {
  return useQuery({
    queryKey: ["class-sessions", roadmapId, status, page],
    placeholderData: (previous, query) =>
      query?.queryKey[1] === roadmapId && query.queryKey[2] === status
        ? keepPreviousData(previous)
        : undefined,
    queryFn: () =>
      unwrap(apiClient.get<ApiResponse<ClassSessionPage>>(
        `/api/learning-roadmaps/${roadmapId}/sessions`,
        { params: { status: status || undefined, page, pageSize: SESSION_PAGE_SIZE } },
      )),
    retry: false,
  });
}

export async function fetchLatestScheduledSession(roadmapId: string, sessionId: string) {
  for (let page = 1; ; page++) {
    const data = await unwrap(apiClient.get<ApiResponse<ClassSessionPage>>(
      `/api/learning-roadmaps/${roadmapId}/sessions`,
      { params: { status: "Scheduled", page, pageSize: SESSION_PAGE_SIZE } },
    ));
    const session = data.items.find((item) => item.id === sessionId);
    if (session) return session;
    if (data.items.length === 0 || page * data.pageSize >= data.totalCount) return null;
  }
}

export function useSessionAction(roadmapId: string) {
  const client = useQueryClient();

  return useMutation({
    mutationFn: async (action: SessionAction): Promise<string> => {
      const { kind, id } = action;
      const sessionUrl = `/api/class-sessions/${id}`;

      if (action.kind === "propose") {
        const { proposedStartAtUtc, proposedEndAtUtc, reason } = action;
        const result = await unwrap(
          apiClient.post<ApiResponse<RescheduleOutcome>>(
            `${sessionUrl}/reschedule-requests`,
            { proposedStartAtUtc, proposedEndAtUtc, reason },
          ),
        );

        return result.outcome === "SessionCancelled"
          ? "Đã hủy buổi học để hai bên sắp xếp lại."
          : "Đã gửi đề nghị đổi lịch cho gia sư.";
      }

      switch (action.kind) {
        case "confirm":
          await unwrap(apiClient.post<ApiResponse<{ id: string }>>(`${sessionUrl}/confirm`));
          return "Đã xác nhận buổi học.";
        case "dispute":
          await unwrap(apiClient.post<ApiResponse<{ id: string }>>(
            `${sessionUrl}/dispute`, { reason: action.reason },
          ));
          return "Đã gửi khiếu nại buổi học. Hãy trao đổi thêm với gia sư qua Tin nhắn.";
        case "accept":
        case "reject":
          await unwrap(apiClient.post<ApiResponse<{ id: string }>>(
            `/api/reschedule-requests/${id}/${kind}`,
          ));
          return kind === "accept" ? "Đã chấp nhận đổi lịch." : "Đã từ chối đề nghị đổi lịch.";
      }
    },
    onSettled: async (_message, error) => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ["class-sessions", roadmapId] }),
        client.invalidateQueries({ queryKey: [...PROGRESS_REPORTS_QUERY_KEY, roadmapId] }),
        client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
        ...(error
          ? [client.invalidateQueries({ queryKey: ["learning-roadmaps", "detail", roadmapId] })]
          : []),
      ]);
    },
  });
}
