import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  ClassSessionPage,
  ClassSessionQueryParams,
  GeneratedSessions,
  ProposeRescheduleRequest,
  RecordDirectSessionRequest,
  RecordSessionRequest,
  RescheduleOutcome,
  RescheduleResult,
  ScheduleSessionRequest,
  SessionResult,
} from "@/types/class-session";

// Mọi buổi học dùng chung tiền tố ["class-sessions", roadmapId] (SCR-TUT-08, SCR-PAR-07)
export const CLASS_SESSIONS_QUERY_KEY = ["class-sessions"] as const;

export const classSessionsQueryKey = (roadmapId: string, params: ClassSessionQueryParams) =>
  ["class-sessions", roadmapId, params] as const;

// Danh sách buổi học của một lộ trình, mới nhất trước (FR-18)
export function useClassSessions(roadmapId: string, params: ClassSessionQueryParams) {
  return useQuery({
    queryKey: classSessionsQueryKey(roadmapId, params),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ClassSessionPage>>(
        `/api/learning-roadmaps/${roadmapId}/sessions`,
        { params }
      );
      return res.data.data;
    },
    placeholderData: keepPreviousData,
  });
}

function useInvalidateSessions() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: CLASS_SESSIONS_QUERY_KEY });
}

// Sinh nối 4 tuần lịch theo khung lịch của lộ trình (FR-18)
export function useGenerateSessions(roadmapId: string) {
  const invalidate = useInvalidateSessions();
  return useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<ApiResponse<GeneratedSessions>>(
        `/api/learning-roadmaps/${roadmapId}/sessions/generate`
      );
      return res.data.data;
    },
    onSettled: invalidate,
  });
}

// Lên lịch một buổi sắp tới (buổi bù, lịch bổ sung) (FR-18)
export function useScheduleSession(roadmapId: string) {
  const invalidate = useInvalidateSessions();
  return useMutation({
    mutationFn: async (body: ScheduleSessionRequest) => {
      const res = await apiClient.post<ApiResponse<SessionResult>>(
        `/api/learning-roadmaps/${roadmapId}/sessions/schedule`,
        body
      );
      return res.data.data;
    },
    onSettled: invalidate,
  });
}

// Ghi nhận buổi đã lên lịch, hoặc ghi nhận trực tiếp buổi đã dạy mà chưa lên lịch (FR-18)
export function useRecordSession(roadmapId: string) {
  const invalidate = useInvalidateSessions();
  return useMutation({
    mutationFn: async (
      input:
        | { sessionId: string; body: RecordSessionRequest }
        | { sessionId: null; body: RecordDirectSessionRequest }
    ) => {
      const url =
        input.sessionId === null
          ? `/api/learning-roadmaps/${roadmapId}/sessions`
          : `/api/class-sessions/${input.sessionId}/record`;
      const res = await apiClient.post<ApiResponse<SessionResult>>(url, input.body);
      return res.data.data;
    },
    onSettled: invalidate,
  });
}

// Hủy buổi đang khiếu nại (FR-19)
export function useCancelSession() {
  const invalidate = useInvalidateSessions();
  return useMutation({
    mutationFn: async (sessionId: string) => {
      const res = await apiClient.post<ApiResponse<SessionResult>>(
        `/api/class-sessions/${sessionId}/cancel`
      );
      return res.data.data;
    },
    onSettled: invalidate,
  });
}

// Đề nghị đổi lịch; lần thứ hai của cùng một bên thì backend hủy buổi (FR-20, D22)
export function useProposeReschedule() {
  const invalidate = useInvalidateSessions();
  return useMutation({
    mutationFn: async ({ sessionId, body }: { sessionId: string; body: ProposeRescheduleRequest }) => {
      const res = await apiClient.post<ApiResponse<RescheduleOutcome>>(
        `/api/class-sessions/${sessionId}/reschedule-requests`,
        body
      );
      return res.data.data;
    },
    onSettled: invalidate,
  });
}

// Chấp nhận hoặc từ chối đề nghị đổi lịch của phụ huynh (FR-20)
export function useRespondReschedule() {
  const invalidate = useInvalidateSessions();
  return useMutation({
    mutationFn: async ({ requestId, accept }: { requestId: string; accept: boolean }) => {
      const res = await apiClient.post<ApiResponse<RescheduleResult>>(
        `/api/reschedule-requests/${requestId}/${accept ? "accept" : "reject"}`
      );
      return res.data.data;
    },
    onSettled: invalidate,
  });
}
